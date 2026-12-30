from typing import List, Dict, Any, Optional
from pydantic import BaseModel
import time
import random
from datetime import datetime
import hashlib
import json
from rich.console import Console
from core.gateway.broker_denial import BrokerDeniedBeforeDispatch
from core.review.budget import AdmissionAdvice, BudgetExceeded
from core.review.diagnostics import emit

console = Console()


def _load_provider(name: str):
    try:
        if name == "ollama":
            from core.gateway.providers import ollama_provider as mod

            return mod
        if name == "openai":
            from core.gateway.providers import openai_provider as mod

            return mod
    except ImportError as exc:
        raise RuntimeError(
            f"LLM backend '{name}' is not installed. "
            f"Install with: pip install 'codeturtle-review[{name}]'"
        ) from exc
    raise KeyError(name)


class GatewayTelemetry(BaseModel):
    """Telemetry for every LLM call."""
    timestamp: datetime
    agent_name: str
    capability: str
    provider: str
    model: str
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    cached_prompt_tokens: Optional[int] = None
    reasoning_tokens: Optional[int] = None
    actual_cost_nano: Optional[int] = None
    latency: float
    retries: int
    estimated_cost: float = 0.0
    success: bool
    error: Optional[str] = None
    finish_reason: Optional[str] = None
    output_truncated: bool = False
    max_output_tokens: Optional[int] = None
    context_tokens: Optional[int] = None
    response_format: str = "text"
    schema_sha256: Optional[str] = None
    prompt_characters: int = 0
    prepared_request_sha256: Optional[str] = None
    token_count: Dict[str, Any] = {}


class GatewayResponse(BaseModel):
    content: Any          # The parsed object for structured output
    model: str
    provider: str
    usage: Dict[str, Any]
    latency: float
    telemetry: GatewayTelemetry


class AIGateway:
    """
    Production-grade AI Gateway.
    """

    def __init__(self):
        self.default_provider = "ollama"
        default_model = "qwen2.5-coder:7b"
        try:
            from config import settings
            if getattr(settings, "ollama_model", None):
                default_model = str(settings.ollama_model).strip()
        except Exception:
            pass

        self.model_registry = {
            "reasoning": {"provider": "ollama", "model": default_model},
            "correctness_review": {"provider": "ollama", "model": default_model},
            "final_recommendation": {"provider": "ollama", "model": default_model},
            "fast": {"provider": "ollama", "model": default_model},
            "summarization": {"provider": "ollama", "model": default_model},
            "code_quality_review": {"provider": "ollama", "model": default_model},
            "security_review": {"provider": "ollama", "model": default_model},
            "testing_review": {"provider": "ollama", "model": default_model},
            "documentation_review": {"provider": "ollama", "model": default_model},
            "performance_review": {"provider": "ollama", "model": default_model},
            "api_compatibility_review": {"provider": "ollama", "model": default_model},
            "context_gathering": {"provider": "ollama", "model": default_model},   # ← Added
            "default": {"provider": "ollama", "model": default_model},
        }
        from config import settings
        backend = str(settings.llm_backend).lower()
        if backend not in {"ollama", "openai"}:
            raise ValueError("Unsupported LLM backend. Choose ollama or openai.")
        if backend == "openai":
            import os
            from config import settings
            model = os.environ.get("OPENAI_MODEL") or settings.openai_model
            for entry in self.model_registry.values():
                entry.update(provider="openai", model=model)

    def _get_provider(self, capability: str):
        config = self.model_registry.get(capability, self.model_registry["default"])
        return _load_provider(config["provider"]), config["model"]

    def assess_budget(
        self,
        prompt: str,
        *,
        capability: str = "correctness_review",
        temperature: float = 0.0,
        max_tokens: int = 1400,
        response_schema: type[BaseModel] | None = None,
        budget=None,
        budget_lane: str = "investigation",
    ) -> AdmissionAdvice:
        """Price an exact prepared payload against current, unreserved headroom.

        A positive result gives no guarantee of provider availability, later
        admission, or actual billing. This performs no provider I/O.
        """
        if budget is not None:
            local = budget.assess(prompt, lane=budget_lane)
            if not local.admissible:
                return local
        try:
            provider, model = self._get_provider(capability)
        except (KeyError, RuntimeError):
            return AdmissionAdvice(None, "provider_unavailable")
        assess = getattr(provider, "assess_prepared", None)
        if not callable(assess):
            return AdmissionAdvice(None, "provider_price_unavailable")
        try:
            prepared = provider.prepare(
                prompt, temperature, max_tokens, model, response_schema=response_schema, token_identity=None,
            )
            return assess(prepared)
        except (BudgetExceeded, ValueError):
            return AdmissionAdvice(False, "provider_request_not_admissible")

    def generate(
        self,
        prompt: str,
        capability: str = "reasoning",
        temperature: float = 0.2,
        max_tokens: int = 1500,
        structured_output: Optional[BaseModel] = None,
        retries: int = 3,
        agent_name: str = "unknown",
        response_schema: type[BaseModel] | None = None,
        budget=None,
        budget_lane="general",
        token_counter=None,
        token_identity=None,
    ) -> GatewayResponse:
        """
        Main entry point for all agents with full observability.

        For compatibility, positive ``retries`` values bound total attempts.
        Zero means one request with no retry; it must never skip generation.
        """
        if retries < 0 or retries > 3:
            raise ValueError("retries must be nonnegative and at most three attempts")
        attempt_limit = max(1, retries)
        if structured_output is not None and response_schema is not None:
            raise ValueError("choose parsed structured_output or raw response_schema")
        provider, model = self._get_provider(capability)
        if provider.__name__.endswith("openai_provider"):
            # A second transmission would reserve and spend again. Fail the attempt instead.
            attempt_limit = 1
        prepared=None
        if callable(getattr(provider,'prepare',None)) and callable(getattr(provider,'invoke_prepared',None)):
            prepared=provider.prepare(prompt,temperature,max_tokens,model,
                response_schema=response_schema or structured_output,token_identity=token_identity)
        elif token_counter is not None or token_identity is not None:
            raise BudgetExceeded('provider has no prepared token admission contract')
        start_time = time.monotonic()
        last_error = None

        for attempt in range(attempt_limit):
            if budget is not None:budget.remaining()
            admitted_count=None
            if prepared is not None:
                from core.gateway.request import admit_tokens
                admitted_count=admit_tokens(prepared.request,token_counter)
            if budget is not None:
                if attempt:
                    budget.reserve(prompt, lane=budget_lane)
                budget.provider_start()
            emit("provider.attempt", agent_name=agent_name, provider=provider.__name__.split('.')[-1],
                 model=model, attempt=attempt+1, output_cap=max_tokens, temperature=temperature,
                 http_attempts="unknown")
            provider_returned = False
            waiting_since = time.monotonic()
            wait_recorded = False
            try:
                if prepared is not None:
                    options={}
                    if budget is not None and provider.__name__.endswith(('openai_provider','ollama_provider')):
                        from config import settings
                        ceiling=float(settings.openai_timeout_seconds) if provider.__name__.endswith('openai_provider') else 120.0
                        options['timeout']=min(ceiling,budget.remaining())
                    if budget is not None and provider.__name__ == "core.gateway.providers.openai_provider":
                        options["before_send"] = budget.remaining
                    response=provider.invoke_prepared(prepared,admitted_count=admitted_count,**options)
                    provider_returned=True
                    if structured_output:response.content=structured_output.model_validate_json(response.content)
                elif structured_output:
                    response = provider.structured_generate(
                        prompt=prompt,
                        schema=structured_output,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        model=model
                    )
                else:
                    schema_options = {"response_schema": response_schema} if response_schema is not None else {}
                    response = provider.generate(
                        prompt=prompt,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        model=model,
                        **schema_options,
                    )

                provider_returned = True
                if budget is not None:
                    budget.record_provider_wait(budget_lane, time.monotonic() - waiting_since)
                    wait_recorded = True
                    budget.provider_finish(success=True)
                if budget is not None:
                    try:budget.remaining()
                    except Exception:
                        emit('provider.late',usage=getattr(response,'usage',None),latency_seconds=time.monotonic()-start_time,reason='cancelled_or_deadline')
                        raise
                latency = time.monotonic() - start_time
                metadata = getattr(response, "metadata", {}) or {}
                event_metadata = metadata if isinstance(metadata, dict) else {}
                emit("provider.succeeded", agent_name=agent_name, attempt=attempt+1,
                     usage=getattr(response, "usage", None), latency_seconds=latency, finish_reason=event_metadata.get("finish_reason"),
                     context_tokens=event_metadata.get("context_tokens"), transport_status="provider_returned")

                telemetry = GatewayTelemetry(
                    timestamp=datetime.now(),
                    agent_name=agent_name,
                    capability=capability,
                    provider=provider.__name__.split('.')[-1],
                    model=model,
                    prompt_tokens=response.usage.get("prompt_tokens"),
                    completion_tokens=response.usage.get("completion_tokens"),
                    total_tokens=(response.usage["prompt_tokens"]+response.usage["completion_tokens"]
                                  if all(type(response.usage.get(k)) is int for k in ("prompt_tokens","completion_tokens")) else None),
                    latency=latency,
                    retries=attempt,
                    cached_prompt_tokens=response.usage.get("cached_prompt_tokens"),
                    reasoning_tokens=response.usage.get("reasoning_tokens"),
                    actual_cost_nano=(metadata.get("spend") or {}).get("actual_nano"),
                    estimated_cost=(metadata.get("spend") or {}).get("reserved_nano",0)/1_000_000_000,
                    success=True,
                    finish_reason=metadata.get("finish_reason"),
                    output_truncated=metadata.get("finish_reason") == "length",
                    max_output_tokens=max_tokens,
                    context_tokens=metadata.get("context_tokens"),
                    response_format=metadata.get("response_format", "text"),
                    schema_sha256=(hashlib.sha256(json.dumps(response_schema.model_json_schema(), sort_keys=True).encode()).hexdigest()
                                   if response_schema is not None else None),
                    prompt_characters=len(prompt),
                    prepared_request_sha256=metadata.get("prepared_request_sha256"),
                    token_count=metadata.get("token_count",{"status":"unavailable","method":"provider_has_no_qualified_counter"}),
                )

                try:
                    console.print(f"[bold green][OK] LLM Call[/bold green] {agent_name} | {capability} | {model} | {latency:.2f}s | Tokens: {telemetry.total_tokens}")
                except Exception:
                    pass

                return GatewayResponse(
                    content=response.content,
                    model=model,
                    provider=provider.__name__.split('.')[-1],
                    usage=response.usage,
                    latency=latency,
                    telemetry=telemetry,
                )

            except Exception as e:
                if budget is not None and not wait_recorded:
                    budget.record_provider_wait(budget_lane, time.monotonic() - waiting_since)
                if isinstance(e,BudgetExceeded):raise
                if isinstance(e, BrokerDeniedBeforeDispatch):
                    if budget is not None:
                        budget.provider_finish(success=False, returned=True)
                        budget.cancel(e.kind)
                    emit("broker.denied", agent_name=agent_name, attempt=attempt+1,
                         reason=e.kind, usage="not_sent", http_attempts=0,
                         transmission_state="confirmed_not_sent", retry_allowed=False)
                    raise
                if budget is not None:
                    budget.provider_finish(success=False,returned=provider_returned)
                emit("gateway.failed" if provider_returned else "provider.failed", agent_name=agent_name, attempt=attempt+1,
                     error_type=type(e).__name__, usage="unknown", http_attempts="unknown")
                kind=getattr(e,"kind",None)
                last_error = kind if kind in {"timeout","transport","malformed_response","http_error","incomplete","refusal","provider_status"} else type(e).__name__
                status=getattr(e,'status_code',None)
                transient=(isinstance(e,(TimeoutError,ConnectionError)) or
                           type(e).__name__ in {'ConnectError','ConnectTimeout','ReadTimeout','TimeoutException'} or
                           type(status) is int and (status==429 or status>=500))
                if attempt == attempt_limit - 1 or not transient or provider_returned:
                    break
                delay=2 ** attempt + random.random()
                emit('provider.retry',attempt=attempt+1,reason=type(e).__name__)
                if budget is not None:
                    budget._cancelled.wait(min(delay,budget.remaining()))
                    budget.remaining()
                else:time.sleep(delay)

        # Failure case
        latency = time.monotonic() - start_time
        telemetry = GatewayTelemetry(
            timestamp=datetime.now(),
            agent_name=agent_name,
            capability=capability,
            provider=provider.__name__.split('.')[-1],
            model=model,
            prompt_tokens=None,
            completion_tokens=None,
            total_tokens=None,
            latency=latency,
            retries=attempt,
            estimated_cost=0.0,
            success=False,
            error=last_error,
        )

        try:
            console.print(f"[bold red][FAIL] LLM Call Failed[/bold red] {agent_name} | {capability} | {model} | {latency:.2f}s | Attempts: {attempt+1}")
        except Exception:
            pass

        raise RuntimeError(f"Gateway failed after {attempt+1} attempt(s): {last_error}")


    def generate_structured(
        self,
        prompt: str,
        schema: BaseModel,
        capability: str = "reasoning",
        temperature: float = 0.2,
        max_tokens: int = 1500,
        retries: int = 3,
        agent_name: str = "unknown",
    ) -> Any:
        """Convenience method for structured output."""
        response = self.generate(
            prompt=prompt,
            capability=capability,
            temperature=temperature,
            max_tokens=max_tokens,
            structured_output=schema,
            retries=retries,
            agent_name=agent_name,
        )
        return response.content  # Returns the parsed Pydantic object directly

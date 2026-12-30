from dataclasses import asdict, dataclass
import hashlib
from ipaddress import ip_address
import json
from urllib.parse import urlsplit, urlunsplit

import httpx
from langchain_ollama import ChatOllama
from langsmith import tracing_context
from ollama._types import ChatRequest
from ollama._client import _copy_messages, _copy_tools
from pydantic import BaseModel
from config import settings
from core.review.diagnostics import emit
from core.gateway.request import PreparedRequest, admit_tokens
from core.review.budget import BudgetExceeded


def endpoint(*, local_only=None):
    """Validate the configured origin without contacting it."""
    local_only = settings.ollama_local_only if local_only is None else local_only
    configured = settings.ollama_base_url
    if not configured or any(char.isspace() or ord(char) < 32 or char == chr(92) for char in configured):
        raise ValueError("Set OLLAMA_BASE_URL to an HTTP or HTTPS Ollama origin.")
    try:
        parsed = urlsplit(configured)
        host, port = parsed.hostname, parsed.port
        if (parsed.scheme not in {"http", "https"} or not host or parsed.username is not None
                or parsed.password is not None or parsed.query or parsed.fragment
                or parsed.path not in {"", "/"}):
            raise ValueError
    except ValueError:
        raise ValueError("Set OLLAMA_BASE_URL to an HTTP or HTTPS Ollama origin.") from None
    if local_only:
        # Resolve the standard alias ourselves so DNS cannot change its address.
        if host == "localhost":
            parsed = parsed._replace(netloc=f"127.0.0.1:{port}" if port is not None else "127.0.0.1")
        else:
            try:
                if not ip_address(host).is_loopback:
                    raise ValueError
            except ValueError:
                raise ValueError("Local-only Ollama requires localhost or a loopback IP address.") from None
    return urlunsplit(parsed._replace(path=""))


def list_models(*, timeout=5.0):
    """Read the configured Ollama inventory without shelling out or generating."""
    url = endpoint() + "/api/tags"
    try:
        with httpx.Client(follow_redirects=False, trust_env=False, timeout=timeout) as client:
            with client.stream("GET", url) as response:
                response.raise_for_status()
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > 1_048_576:
                        raise ValueError
        rows = json.loads(body)["models"]
        if not isinstance(rows, list):
            raise ValueError
        models = []
        for row in rows:
            name = row.get("name") or row.get("model") if isinstance(row, dict) else None
            if not isinstance(name, str) or not name.strip() or len(name) > 256:
                raise ValueError
            models.append(name)
        return sorted(set(models))
    except httpx.HTTPError:
        raise RuntimeError("Ollama inventory is unavailable. Check OLLAMA_BASE_URL and start Ollama.") from None
    except (ValueError, KeyError, TypeError, RecursionError):
        raise RuntimeError("Ollama returned an invalid model inventory.") from None


def _usage(response) -> dict:
    usage = dict(getattr(response, 'usage_metadata', None) or {})
    meta = dict(getattr(response, 'response_metadata', None) or {})
    def measured(primary, fallback):
        value=usage.get(primary)
        if value is None:value=meta.get(fallback)
        return value if type(value) is int and value>=0 else None
    return {'prompt_tokens':measured('input_tokens','prompt_eval_count'),
            'completion_tokens':measured('output_tokens','eval_count')}


class OllamaResponse:
    def __init__(self, content, model: str, usage: dict, metadata: dict | None = None):
        self.content = content
        self.model = model
        self.usage = usage
        self.metadata = metadata or {}


def _payload(params):
    # Same installed SDK normalization as Client.chat; null fields are not sent.
    params=dict(params)
    params['tools']=list(_copy_tools(params.get('tools')))
    params['messages']=list(_copy_messages(params.get('messages')))
    return json.dumps(ChatRequest(**params).model_dump(mode='json',exclude_none=True),sort_keys=True,separators=(',',':'))


@dataclass(frozen=True)
class PreparedCall:
    request: PreparedRequest
    prompt: str
    llm: object


def prepare(prompt, temperature=0.2, max_tokens=1500, model='qwen2.5-coder:7b', response_schema=None, *, token_identity=None):
    base_url = endpoint()
    if settings.ollama_local_only and (
        model.endswith("-cloud") or model.endswith(":cloud") or model.startswith("ollama.com/")
    ):
        raise ValueError("Local-only Ollama requires a locally installed model.")
    client_options = {"timeout": 120.0, "trust_env": False, "follow_redirects": False}
    if settings.ollama_local_only:
        # The Ollama SDK supplies its environment key if Authorization is absent.
        client_options["headers"] = {"Authorization": "None"}
    llm=ChatOllama(model=model,temperature=temperature,num_predict=max_tokens,
        num_ctx=settings.ollama_context_tokens,
        format=response_schema.model_json_schema() if response_schema is not None else None,
        base_url=base_url,client_kwargs=client_options)
    if settings.ollama_local_only:
        llm._client._client.headers.pop("Authorization", None)
        llm._async_client._client.headers.pop("Authorization", None)
    messages=llm._convert_input(prompt).to_messages()
    payload=_payload(llm._chat_params(messages))
    request=PreparedRequest(payload,hashlib.sha256(base_url.encode()).hexdigest(),token_identity)
    return PreparedCall(request,prompt,llm)


class _PreparedClient:
    """Assert equality at the actual SDK boundary, then send immutable parameters."""
    def __init__(self,client,request):self.client,self.request=client,request
    def chat(self,**params):
        if _payload(params)!=self.request.payload:
            raise BudgetExceeded('invoked request differs from admitted prepared request')
        return self.client.chat(**json.loads(self.request.payload))


def invoke_prepared(call, *, token_counter=None, admitted_count=None, timeout=None):
    # Gateway admits before provider_start; direct callers use the same check.
    class Admitted:
        def count(self,request):return admitted_count
    count=admit_tokens(call.request,Admitted() if admitted_count is not None else token_counter)
    llm=call.llm
    if timeout is not None:
        import math
        if not math.isfinite(timeout) or timeout<=0:raise BudgetExceeded('provider deadline expired')
        # Timeout is a transport option, not part of model input/identity.
        import httpx
        client=llm._client.client if isinstance(llm._client,_PreparedClient) else llm._client
        client._client.timeout=httpx.Timeout(timeout)
    client=llm._client
    # The same call object can be retried without nesting transport guards.
    if isinstance(client,_PreparedClient):client=client.client
    llm._client=_PreparedClient(client,call.request)
    with tracing_context(enabled=False):
        response=llm.invoke(call.prompt)
    payload=json.loads(call.request.payload)
    meta=response.response_metadata or {}
    emit('ollama.usage',prompt_tokens=meta.get('prompt_eval_count'),completion_tokens=meta.get('eval_count'),
         cached_prompt_tokens=meta.get('prompt_eval_cached_count'),context_tokens=call.request.context_tokens,
         output_cap=call.request.output_tokens,finish_reason=meta.get('done_reason'),
         prepared_request_sha256=call.request.id,token_count=asdict(count))
    return OllamaResponse(response.content,payload['model'],_usage(response),
        {'finish_reason':meta.get('done_reason'),'context_tokens':call.request.context_tokens,
         'response_format':'json_schema' if payload.get('format') else 'text',
         'prepared_request_sha256':call.request.id,'token_count':asdict(count)})


def structured_generate(prompt: str, schema: type[BaseModel], temperature=0.2, max_tokens=1500, model='qwen2.5-coder:7b'):
    response=generate(prompt,temperature,max_tokens,model,response_schema=schema)
    response.content=schema.model_validate_json(response.content)
    return response


def generate(prompt: str, temperature=0.2, max_tokens=1500, model='qwen2.5-coder:7b', response_schema=None, *, token_counter=None, token_identity=None):
    return invoke_prepared(prepare(prompt,temperature,max_tokens,model,response_schema,token_identity=token_identity),token_counter=token_counter)

from dataclasses import asdict, dataclass
import hashlib
import json
from langchain_ollama import ChatOllama
from ollama._types import ChatRequest
from ollama._client import _copy_messages, _copy_tools
from pydantic import BaseModel
from config import settings
from core.review.diagnostics import emit
from core.gateway.request import PreparedRequest, admit_tokens
from core.review.budget import BudgetExceeded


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
    llm=ChatOllama(model=model,temperature=temperature,num_predict=max_tokens,
        num_ctx=settings.ollama_context_tokens,
        format=response_schema.model_json_schema() if response_schema is not None else None,
        base_url=settings.ollama_base_url,client_kwargs={'timeout':120.0})
    messages=llm._convert_input(prompt).to_messages()
    payload=_payload(llm._chat_params(messages))
    request=PreparedRequest(payload,hashlib.sha256(settings.ollama_base_url.encode()).hexdigest(),token_identity)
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

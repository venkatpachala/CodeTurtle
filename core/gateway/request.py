"""Immutable provider input and truthful, explicitly qualified token admission.

No tokenizer is supplied here. An injected counter only qualifies mechanics;
real model/template parity requires independently established identities.
"""
from dataclasses import asdict, dataclass
import hashlib
import json
from typing import Literal
from core.review.budget import BudgetExceeded


@dataclass(frozen=True)
class TokenIdentity:
    model_digest: str
    template_digest: str
    tokenizer_digest: str
    renderer: str

    def qualified(self):
        return all(isinstance(v,str) and bool(v.strip()) for v in asdict(self).values())


@dataclass(frozen=True)
class PreparedRequest:
    payload: str
    endpoint_sha256: str
    identity: TokenIdentity | None = None

    @property
    def id(self):
        return hashlib.sha256(json.dumps(asdict(self),sort_keys=True).encode()).hexdigest()

    @property
    def context_tokens(self):return json.loads(self.payload)['options']['num_ctx']

    @property
    def output_tokens(self):return json.loads(self.payload)['options']['num_predict']


@dataclass(frozen=True)
class TokenCount:
    status: Literal['exact','estimated','unavailable']
    tokens: int | None
    method: str
    request_id: str
    identity: TokenIdentity | None = None

    def __post_init__(self):
        if self.status not in {'exact','estimated','unavailable'}:
            raise ValueError('invalid token status')
        if self.status=='unavailable':
            if self.tokens is not None:raise ValueError('unavailable count must be null')
        elif type(self.tokens) is not int or self.tokens<0:
            raise ValueError('invalid token count')


def admit_tokens(request, counter=None):
    result=(counter.count(request) if counter is not None else
            TokenCount('unavailable',None,'model_tokenizer_and_server_template_unqualified',request.id))
    if not isinstance(result,TokenCount) or result.request_id!=request.id:
        raise BudgetExceeded('token count is not bound to prepared request')
    if result.status=='exact':
        if (request.identity is None or not request.identity.qualified() or result.identity!=request.identity):
            raise BudgetExceeded('exact token identity is unqualified or mismatched')
        if (type(request.context_tokens) is not int or type(request.output_tokens) is not int
                or request.output_tokens<0 or request.context_tokens<=0
                or result.tokens+request.output_tokens>request.context_tokens):
            raise BudgetExceeded('prepared input plus output reservation exceeds model context')
    return result

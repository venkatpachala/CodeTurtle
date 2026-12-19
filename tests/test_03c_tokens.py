"""Injected counting qualifies mechanics only; HTTP fixture is never a model."""
import json
import pytest
from tests.test_gateway_http import ollama_server,StructuredReply
from core.gateway.providers import ollama_provider as provider
from core.gateway.request import TokenCount,TokenIdentity
from core.review.budget import BudgetExceeded

IDENTITY=TokenIdentity(model_digest='injected-model',template_digest='injected-template',tokenizer_digest='injected-tokenizer',renderer='fixture-only')


def test_prepared_equals_actual_sdk_request(ollama_server):
    requests,_=ollama_server
    call=provider.prepare('Unicode λ \\"',temperature=0,max_tokens=16,model='gateway-fixture',response_schema=StructuredReply)
    response=provider.invoke_prepared(call)
    assert requests[0]['body']==json.loads(call.request.payload)
    assert response.metadata['prepared_request_sha256']==call.request.id
    assert response.metadata['token_count']['status']=='unavailable'


@pytest.mark.parametrize('overflow',[False,True])
def test_injected_exact_boundary_includes_unchanged_output_reservation(ollama_server,overflow):
    requests,_=ollama_server
    call=provider.prepare('x',max_tokens=16,model='gateway-fixture',token_identity=IDENTITY)
    class Counter:
        def count(self,request):
            return TokenCount('exact',request.context_tokens-16+int(overflow),'injected-only',request.id,IDENTITY)
    if overflow:
        with pytest.raises(BudgetExceeded):provider.invoke_prepared(call,token_counter=Counter())
        assert not requests
    else:
        assert provider.invoke_prepared(call,token_counter=Counter()).metadata['token_count']['status']=='exact'
        assert len(requests)==1


def test_exact_counter_without_matching_model_template_is_not_qualified(ollama_server):
    requests,_=ollama_server
    call=provider.prepare('x',max_tokens=16,model='gateway-fixture')
    class Counter:
        def count(self,request):return TokenCount('exact',1,'injected-only',request.id,IDENTITY)
    with pytest.raises(BudgetExceeded):provider.invoke_prepared(call,token_counter=Counter())
    assert not requests


def test_absent_usage_is_unknown_and_measured_zero_is_zero():
    from types import SimpleNamespace
    assert provider._usage(SimpleNamespace(usage_metadata={},response_metadata={}))=={'prompt_tokens':None,'completion_tokens':None}
    assert provider._usage(SimpleNamespace(usage_metadata={'input_tokens':0,'output_tokens':0},response_metadata={}))=={'prompt_tokens':0,'completion_tokens':0}


def test_gateway_token_denial_does_not_consume_provider_attempt(ollama_server):
    from core.gateway.gateway import AIGateway
    from core.review.budget import ReviewBudget
    requests,_=ollama_server
    budget=ReviewBudget();budget.reserve('x')
    class Counter:
        def count(self,request):return TokenCount('exact',request.context_tokens,'injected-only',request.id,IDENTITY)
    with pytest.raises(BudgetExceeded):
        AIGateway().generate('x',max_tokens=16,retries=3,budget=budget,token_identity=IDENTITY,token_counter=Counter())
    assert budget.provider_attempts==budget.provider_failures==budget.provider_successes==0
    assert not requests


def test_prepared_mutation_is_denied_before_transport(ollama_server):
    requests,_=ollama_server
    call=provider.prepare('x',max_tokens=16,model='gateway-fixture')
    call.llm.num_predict=17
    with pytest.raises(BudgetExceeded,match='differs'):provider.invoke_prepared(call)
    assert not requests


def test_retries_use_same_prepared_request_and_recount(ollama_server,monkeypatch):
    from core.gateway.gateway import AIGateway
    requests,state=ollama_server
    state['failures']=1
    seen=[]
    class Counter:
        def count(self,request):
            seen.append(request.id)
            return TokenCount('estimated',20,'injected-estimate-only',request.id)
    import importlib
    monkeypatch.setattr(importlib.import_module('core.gateway.gateway').time,'sleep',lambda _:None)
    response=AIGateway().generate('λ',response_schema=StructuredReply,max_tokens=16,retries=2,token_counter=Counter())
    assert len(requests)==2 and requests[0]['body']==requests[1]['body']
    assert len(seen)==2 and len(set(seen))==1
    assert response.telemetry.token_count['status']=='estimated'


def test_missing_real_sdk_response_counts_stay_unknown(ollama_server):
    from core.gateway.gateway import AIGateway
    requests,state=ollama_server;state['omit_usage']=True
    result=AIGateway().generate('no counts',retries=0,max_tokens=16)
    assert len(requests)==1 and result.telemetry.success
    assert result.usage=={'prompt_tokens':None,'completion_tokens':None}
    assert result.telemetry.total_tokens is None
    assert result.telemetry.token_count['status']=='unavailable'


def test_count_bound_to_other_request_denies_transport(ollama_server):
    requests,_=ollama_server
    call=provider.prepare('x',max_tokens=16,model='gateway-fixture',token_identity=IDENTITY)
    class Counter:
        def count(self,request):return TokenCount('exact',1,'fixture-only','foreign-request',IDENTITY)
    with pytest.raises(BudgetExceeded,match='bound'):provider.invoke_prepared(call,token_counter=Counter())
    assert not requests


def test_identity_mismatch_denies_transport(ollama_server):
    from dataclasses import replace
    requests,_=ollama_server
    call=provider.prepare('x',max_tokens=16,model='gateway-fixture',token_identity=IDENTITY)
    class Counter:
        def count(self,request):return TokenCount('exact',1,'fixture-only',request.id,replace(IDENTITY,template_digest='changed'))
    with pytest.raises(BudgetExceeded,match='mismatched'):provider.invoke_prepared(call,token_counter=Counter())
    assert not requests

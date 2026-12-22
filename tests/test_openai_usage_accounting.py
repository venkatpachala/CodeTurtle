"""Offline native usage-shape regressions; no API calls."""
import json
import pytest
from core.gateway.providers import openai_provider as provider
from core.gateway.pricing import quote_nano
from core.gateway.spend import SpendLedger,install_ledger


def usage(input_tokens=12000,output_tokens=100,cached=4000,write30=3000,write12=4000):
 return {'input_tokens':input_tokens,'output_tokens':output_tokens,'input_tokens_details':{'cached_tokens':cached,'cache_write_tokens':write30+write12,'cache_write_tokens_details':{'ttl_30m_tokens':write30,'ttl_12h_tokens':write12}}}

def test_nested_lifetime_usage_is_preserved():
 u=provider._usage({'usage':usage()});assert u is not None
 assert u['input_tokens_details']['ttl_30m_tokens']==3000
 assert u['input_tokens_details']['ttl_12h_tokens']==4000

def test_token_partition_does_not_double_charge_writes():
 assert quote_nano('gpt-6.2-sol',12000,100,cached_tokens=4000,write_30m_tokens=3000,write_12h_tokens=4000)==30900000
 assert quote_nano('gpt-6.2-sol',7697,285,write_30m_tokens=7694)==22091000

@pytest.mark.parametrize('details',[{'cached_tokens':5,'cache_write_tokens':6,'cache_write_tokens_details':{'ttl_30m_tokens':6,'ttl_12h_tokens':0}}, {'cache_write_tokens':4}, {'cache_write_tokens':3,'cache_write_tokens_details':{'ttl_30m_tokens':4,'ttl_12h_tokens':0}}, {'cache_write_tokens_details':{'ttl_30m_tokens':True,'ttl_12h_tokens':0}}])
def test_invalid_or_unpriced_write_usage_is_unavailable(details):
 assert provider._usage({'usage':{'input_tokens':10,'output_tokens':1,'input_tokens_details':details}}) is None

@pytest.mark.parametrize('cached,write30,write12',[(10,1,0),(0,10,1),(11,0,0)])
def test_overlapping_input_buckets_are_rejected(cached,write30,write12):
 with pytest.raises(ValueError):quote_nano('gpt-6.2-sol',10,1,cached_tokens=cached,write_30m_tokens=write30,write_12h_tokens=write12)

def test_legacy_flat_lifetimes_remain_supported():
 u=provider._usage({'usage':{'input_tokens':10,'output_tokens':1,'input_tokens_details':{'cached_tokens':2,'ttl_30m_tokens':3,'ttl_12h_tokens':4}}})
 assert u['input_tokens_details']['ttl_30m_tokens']==3

def test_actual_serialized_invocation_reconciles_both_lifetimes():
 ledger=SpendLedger(limit_nano=1_000_000_000,lanes={'sol_baseline':1_000_000_000},allow_estimates=True);install_ledger(ledger)
 try:
  body={'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'ok'}]}],'usage':usage()}
  calls=[]
  def transport(url,headers,payload,timeout):calls.append(payload);return 200,json.dumps(body).encode()
  response=provider.invoke_prepared(provider.prepare('x'*60000,model='gpt-6.2-sol',max_tokens=1400,lane='sol_baseline'),api_key='offline-fixture-only',transport=transport)
  assert ledger.spent_nano==30900000 and len(calls)==1
  assert response.usage['cache_write_30m_tokens']==3000 and response.usage['cache_write_12h_tokens']==4000
 finally:install_ledger(None)

def test_unpriced_usage_halts_instead_of_claiming_zero_write_cost():
 ledger=SpendLedger(limit_nano=1_000_000_000,lanes={'sol_baseline':1_000_000_000},allow_estimates=True);install_ledger(ledger)
 try:
  body={'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'ok'}]}],'usage':{'input_tokens':10,'output_tokens':1,'input_tokens_details':{'cache_write_tokens':4}}}
  provider.invoke_prepared(provider.prepare('offline',model='gpt-6.2-sol',max_tokens=1100,lane='sol_baseline'),api_key='offline-fixture-only',transport=lambda *a:(200,json.dumps(body).encode()))
  assert ledger.missing_usage==1 and ledger.halted
 finally:install_ledger(None)

@pytest.mark.parametrize('details',['malformed',None,{'cache_write_tokens':None},{'cache_write_tokens_details':None},{'cache_write_tokens_details':{'ttl_30m_tokens':None,'ttl_12h_tokens':0}}])
def test_explicitly_invalid_cache_metadata_halts_actual_invocation(details):
 ledger=SpendLedger(limit_nano=1_000_000_000,lanes={'sol_baseline':1_000_000_000},allow_estimates=True);install_ledger(ledger)
 try:
  body={'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'ok'}]}],'usage':{'input_tokens':10,'output_tokens':1,'input_tokens_details':details}}
  provider.invoke_prepared(provider.prepare('offline',model='gpt-6.2-sol',max_tokens=1100,lane='sol_baseline'),api_key='offline-fixture-only',transport=lambda *a:(200,json.dumps(body).encode()))
  assert ledger.missing_usage==1 and ledger.halted
 finally:install_ledger(None)

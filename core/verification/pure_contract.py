"""Replay a narrow pure transition and independently challenge its user contract."""
from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Literal
import json

from core.domain.observations import SourceCitation
from core.intelligence.behavior import build_behavior_context
from core.intelligence.contract_question import question


def direct_call_inputs(trigger, symbol, parameters=None):
    """The existing bounded keyword-call parser, shared with record replay."""
    try:
        call=ast.parse(trigger,mode="eval").body
        if not isinstance(call,ast.Call) or not isinstance(call.func,ast.Name) or call.func.id!=symbol or (call.args and parameters is None):
            return None
        if len(trigger)>1000 or len(list(ast.walk(call)))>100:
            return None
        inputs={kw.arg:ast.literal_eval(kw.value) for kw in call.keywords if kw.arg is not None}
        if len(inputs)!=len(call.keywords): return None
        if parameters is not None:
            if len(call.args)>len(parameters) or any(isinstance(x,ast.Starred) for x in call.args): return None
            positional=dict(zip(parameters,(ast.literal_eval(x) for x in call.args)))
            if positional.keys() & inputs.keys(): return None
            inputs=positional|inputs
            if set(inputs)!=set(parameters): return None
    except (ValueError,SyntaxError,RecursionError):
        return None
    return inputs


def supported_transition(candidate, bundle, provider, snapshot, observations):
    if bundle is None:
        return None
    requirements=[r for r in bundle.requirements if candidate.file in r.get("paths",[])
                  and r.get("acceptance_criterion")==candidate.invariant]
    if len(requirements)!=1:
        return None
    from core.intelligence.behavior import _functions, compare_invocation, Unsupported
    pair={side:next((o for o in observations if o.path==candidate.file and o.revision_side==side
              and o.snapshot_id==snapshot.id and o.revision_sha==snapshot.revision(side)
              and o.scope=='file' and o.status=='success'),None) for side in ('base','head')}
    if any(o is None for o in pair.values()):return None
    try:
        parameters=_functions(pair['head'].text)[candidate.symbol][2]
    except (KeyError,SyntaxError,Unsupported,RecursionError):return None
    inputs=direct_call_inputs(candidate.violating_condition,candidate.symbol,parameters)
    if inputs is None:return None
    fact=compare_invocation(pair['base'].text,pair['head'].text,candidate.symbol,inputs)
    if fact is not None:
        for fact in (fact,):
            if (candidate.execution_path!=[candidate.symbol] or candidate.expected!=fact['base']['value']
                    or candidate.actual!=fact['head']['value'] or fact['base']==fact['head']
                    or candidate.existing_code.strip()!=fact['head_operation'].strip()
                    or candidate.start_line!=fact['head_line']):continue
            citations=[]
            for side in ("base","head"):
                start=fact[side+"_line"];code=fact[side+"_operation"]
                end=start+len(code.splitlines())-1
                observation=next((obs for obs in observations if obs.path==candidate.file and obs.revision_side==side
                                  and obs.status=="success" and obs.start_line<=start<=end<=obs.end_line),None)
                if observation is None: return None
                citation=SourceCitation(observation_id=observation.id,start_line=start,end_line=end,quote=code)
                citation.validate_against({obs.id:obs for obs in observations});citations.append(citation)
            options,package=question(fact,requirements,challenge=True)
            return {"options":options,"package":package,"fact":fact,"requirement":requirements[0],"citations":citations}
    return None


@dataclass(frozen=True)
class TransitionMapping:
    """Eligibility is separate from matching a concrete sampled transition."""
    status: Literal["ineligible", "eligible_unresolved", "qualified"]
    reason: str
    transition: dict | None = None


def qualify_transition(candidate, bundle, provider, snapshot, observations):
    """Classify only the existing pure domain; never invent an invocation.

    A qualified *mapping* still needs the neutral expectation challenge.
    No sampled difference is not equivalence or eligibility for generic fallback.
    """
    if candidate.execution_path != [candidate.symbol]:
        return TransitionMapping("ineligible", "multi-symbol behavior is outside direct pure-result scope")
    if bundle is None or not any(candidate.file in r.get("paths", []) and
            r.get("acceptance_criterion") == candidate.invariant for r in bundle.requirements):
        return TransitionMapping("ineligible", "no applicable authenticated requirement")
    if not all(any(o.path == candidate.file and o.revision_side == side and o.status == "success"
                   and o.scope == "file" for o in observations) for side in ("base", "head")):
        return TransitionMapping("eligible_unresolved", "complete source pair unavailable to establish bounded eligibility")
    from core.intelligence.behavior import _functions, Unsupported
    try:
        # Reuse the authenticated complete captures, not another unbudgeted read.
        functions = [_functions(next(o.text for o in observations if o.path == candidate.file and
                     o.revision_side == side and o.status == "success" and o.scope == "file"))
                     for side in ("base", "head")]
    except (Unsupported, SyntaxError, RecursionError):
        return TransitionMapping("ineligible", "source outside existing pure domain")
    if any(candidate.symbol not in group for group in functions):
        return TransitionMapping("ineligible", "symbol outside existing pure domain")
    if functions[0][candidate.symbol][2] != functions[1][candidate.symbol][2]:
        return TransitionMapping("ineligible", "changed parameter binding is outside existing pure transition domain")
    transition = supported_transition(candidate, bundle, provider, snapshot, observations)
    if transition is None:
        return TransitionMapping("eligible_unresolved", "no exact supported invocation, outcomes and operation mapping")
    return TransitionMapping("qualified", "exact bounded transition mapping; expectation not yet qualified", transition)


def validate_current_expectation(record, observations, requirements=None):
    """Reapply current eligibility on replay, leaving historical records intact.

    Canonical consumers pass their original requirements, so dropping behavior
    metadata cannot turn an eligible claim into an unqualified generic finding.
    """
    from core.verification.citation_catalog import PROTOCOL, LEGACY_PROTOCOL
    if (record.prompt_version not in (PROTOCOL,LEGACY_PROTOCOL) or record.verification_method != "model" or
            record.verdict == "unresolved" or record.contract_check is not None or record.claim is None):
        return
    claim = record.claim
    if tuple(claim.execution_path) != (claim.symbol,):
        return
    if requirements is None:
        applicable = bool(record.behavior and record.behavior.requirement_refs)
    else:
        applicable = any(r.acceptance_criterion == claim.invariant and claim.file in r.paths for r in requirements)
    if not applicable:
        return
    from core.intelligence.behavior import _functions, Unsupported
    pair = [next((o for o in observations.values() if o.path == claim.file and
            o.revision_side == side and o.snapshot_id == record.snapshot_id and
            o.status == "success" and o.scope == "file"), None) for side in ("base", "head")]
    if any(o is None for o in pair):
        raise ValueError("current requirement claim needs complete source or explicit unresolved recapture")
    try:
        functions = [_functions(o.text) for o in pair]
        eligible = (all(claim.symbol in f for f in functions) and
                    functions[0][claim.symbol][2] == functions[1][claim.symbol][2])
    except (Unsupported, SyntaxError, RecursionError):
        eligible = False
    if eligible:
        raise ValueError("current bounded claim requires qualified expectation; generic replay is insufficient")

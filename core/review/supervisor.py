"""Bounded per-bundle semantic work. Verification remains a separate serial gate."""
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from copy import copy

from core.review.evidence_transport import EvidenceView
from core.review.budget import BudgetExceeded


def roles_for(bundle):
    roles = []
    changes = bundle.change_context.get('changes', ())
    if any(c.get('signature_changed') or c.get('head_declarations') or
           c.get('status') == 'removed' for c in changes):
        roles.append('api_compatibility')
    if any(c.get('kind') in ('function','async_function','class') for c in changes):
        roles.append('behavior')
    if bundle.requirements or any((u.get('kind') if isinstance(u,dict) else u.kind)=='test'
                                  for u in bundle.units):
        roles.append('contract_and_tests')
    return roles or ['behavior']


FOCUS = {
    'api_compatibility': 'Compare runtime signatures, defaults, overloads and binding at unchanged call sites.',
    'behavior': 'Trace changed predicates, failures, transformations and observable effects for concrete inputs.',
    'contract_and_tests': 'Check assertions, public scope, changed requirements and evidence of intentional repair.'
}


def prepare_parallel(agent, jobs, view, workers):
    """Join in submission order. Only immutable evidence crosses task boundaries."""
    def worker(bundle, tools):
        local = copy(agent)
        local.usage_records = []
        tools.evidence_view = EvidenceView(view.provider,view.snapshot,intent=view.intent)
        try:
            local.budget.remaining()
            return local.run_result(bundle, tools), local.usage_records
        except Exception as exc:
            from core.agent.bundle_agent import AgentRunResult
            return AgentRunResult(status='BUDGET_EXHAUSTED' if isinstance(exc,BudgetExceeded) else 'EXCEPTION',
                                  exception=type(exc).__name__, discovery_protocol='semantic-v1'), local.usage_records

    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix='ct-review') as pool:
        futures = [pool.submit(copy_context().run,worker,b,t) for b,t in jobs]
        for (_,tools),future in zip(jobs,futures):
            result,usage = future.result()
            agent.usage_records.extend(usage)
            # Join through the canonical collision check. Registration never
            # grants authority; consumers still authenticate against the snapshot.
            view.register(tools.evidence_view.observations.values())
            view.origins.update(tools.evidence_view.origins)
            tools.prepared_result = result


def aggregate(candidates, records):
    """Deduplicate only identical scoped allegations within the same review."""
    from core.review.evidence_transport import merge_contexts
    index = {(r['bundle_id'],h['id']):h for r in records for h in r.get('hypotheses',())
             if isinstance(h,dict) and h.get('root_cause_id') and h.get('id')}
    retained, seen = [], {}
    for candidate in candidates:
        ref = (candidate.bundle_id,candidate.hypothesis_id)
        hyp = index.get(ref)
        ctx = candidate.evidence_context
        if not hyp or not ctx or candidate.source != 'agent':
            retained.append(candidate)
            continue
        key = (ctx.snapshot_id,hyp['root_cause_id'],candidate.file,candidate.symbol,
               candidate.start_line,candidate.claim,candidate.violating_condition,
               candidate.invariant,ctx.requirements,ctx.required_paths)
        hyp['contributors'] = [list(ref)]
        if key in seen:
            original, origin = seen[key]
            try:
                original.evidence_context = merge_contexts(original.evidence_context,ctx)
            except ValueError:
                retained.append(candidate)
                continue
            origin['contributors'].append(list(ref))
            hyp['duplicate_of'] = origin['contributors'][0]
        else:
            seen[key] = (candidate,hyp)
            retained.append(candidate)
    return retained

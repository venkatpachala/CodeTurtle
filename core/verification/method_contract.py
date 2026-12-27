"""Independent bounded method contract rule using exact source authority."""
from core.domain.finding_verification import FindingDecision
from core.domain.observations import SourceCitation
from core.intelligence.receiver_provenance import method_comparison

RULE_ID = 'python-constructed-method-contract-v1'


def verify_method(candidate, observations):
    if tuple(candidate.execution_path) != (candidate.symbol,):
        return None
    facts = method_comparison(observations, candidate.file, candidate.symbol, candidate.violating_condition)
    if facts['status'] != 'evaluated':
        return None
    base, head = facts['base'], facts['head']
    if head['intentional_break']:
        return None
    requirement = f"Compatibility contract: {base['trigger']} returns {candidate.expected}."
    if candidate.invariant != requirement or base['contract'] != requirement or head['contract'] != requirement:
        return None
    if (base['outcome'] != {'kind': 'return_value', 'value': candidate.expected}
            or head['outcome']['value'] != candidate.actual or base['outcome'] == head['outcome']):
        return None
    by_id = {o.id: o for o in observations}
    citations = []
    for fact in (base, head):
        obs = by_id[fact['observation_id']]
        start, end = fact['operation_range']
        text = '\n'.join(obs.text.splitlines()[start - 1:end])
        if fact is head and candidate.existing_code.strip() not in text:
            return None
        citations.append(SourceCitation(observation_id=obs.id, start_line=start, end_line=end, quote=text))
    return FindingDecision(verdict='supported', checked_trigger=candidate.violating_condition,
        rationale='Authenticated unchanged compatibility contract and independently reconstructed fresh receiver establish the introduced result difference.',
        path_analysis='Bounded AST constructor assignments, argument binding and selected branch replay for the exact explicit invocation.',
        supporting_citations=tuple(citations), counter_citations=(), missing_evidence=())

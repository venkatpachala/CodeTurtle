"""Offline qualification of common-discovery prompt ablations.

All arms reuse canonical admission and retrieval preparation. Diff-only is a
*prompt* ablation, not a repository-unavailable product baseline. Preparation
work remains charged. No native execution entry point is provided here.
"""
from __future__ import annotations

from dataclasses import dataclass
import json

from core.agent.bundle_agent import BundleAgent
from core.agent.semantic import DISCOVER, canonical_requirement_reference
from core.review.budget import BudgetExceeded
from core.review.context_budget import context_character_limit


@dataclass(frozen=True)
class CapturedDiscovery:
    prompt: str
    schema: type
    max_tokens: int
    preparation: dict


@dataclass(frozen=True)
class PreparedArm:
    arm: str
    call: object
    schema: type
    preparation: dict


class _Captured(BaseException):
    # Exit BEFORE provider invocation without the runtime classifying this
    # deliberate capture as a successful review or retrying the request.
    def __init__(self, prompt, schema, cap):
        self.prompt, self.schema, self.cap = prompt, schema, cap


def capture_discovery(bundle, tools, *, budget):
    """Capture first admitted batch using actual default semantic construction.

    This captures one batch, not all PR coverage. Tools/budget are not reset.
    Callers must export any remaining units as not attempted, never as clean.
    """
    class CaptureAgent(BundleAgent):
        def _complete(self, prompt, response_schema=None, *, stage='discovery', max_tokens=1400):
            if stage != 'semantic_discovery':
                raise ValueError('expected first native semantic discovery request')
            raise _Captured(prompt, response_schema, max_tokens)
    agent = CaptureAgent(discovery_protocol='semantic')
    agent.budget = budget
    try:
        agent.run_result(bundle, tools)
    except _Captured as captured:
        return _record_capture(captured, tools)
    raise ValueError('no discovery request admitted; preserve as unavailable')


def prepare_arm(captured, arm, *, provider, model, effort='low', character_cap=None):
    """Project already packed canonical inputs, then use real provider prepare.

    Never accepts oracle fields or arbitrary prompt templates. No transmission,
    ledger override, model selection fallback, or token qualification occurs.
    """
    if arm not in {'diff_only', 'repository_context', 'full_codeturtle'}:
        raise ValueError('unknown comparison arm')
    prefix, separator, encoded = captured.prompt.partition('\nPACKAGE\n')
    from itertools import permutations
    from core.review.source_tools import GUIDE
    from core.review.supervisor import FOCUS
    suffixes = {''} | {'\n'.join(items) for size in range(1, len(FOCUS) + 1)
                       for items in permutations(FOCUS.values(), size)}
    instructions = {DISCOVER + navigation + suffix for navigation in ('', GUIDE) for suffix in suffixes}
    if not separator or prefix not in instructions:
        raise ValueError('not the canonical semantic discovery instruction')
    package = json.loads(encoded)
    # All model-facing fields originate in canonical snapshot preparation.
    common = {'units', 'explicit_requirements'}
    contextual = common | {'related_tests', 'impact_context'}
    if arm != 'full_codeturtle':
        allowed = common if arm == 'diff_only' else contextual
        package = {key: value if key in allowed else ([] if isinstance(value, list) else {})
                   for key, value in package.items()}
        prompt = prefix + '\nPACKAGE\n' + json.dumps(package)
    else:
        prompt = captured.prompt
    cap = context_character_limit() if character_cap is None else min(character_cap, context_character_limit())
    if len(prompt) > cap:
        raise BudgetExceeded('comparison prompt admission budget exhausted')
    if provider == 'openai':
        from core.gateway.providers.openai_provider import prepare
        call = prepare(prompt, model=model, max_tokens=captured.max_tokens,
                       response_schema=captured.schema, effort=effort)
    elif provider == 'ollama':
        from core.gateway.providers.ollama_provider import prepare
        call = prepare(prompt, temperature=0, model=model, max_tokens=captured.max_tokens,
                       response_schema=captured.schema)
    else:
        raise ValueError('unsupported comparison provider')
    return PreparedArm(arm, call, captured.schema, captured.preparation)


def extract_discovery(captured, text):
    """Use canonical schema and requirement binding; retain raw, never promote."""
    from core.agent.parse import parse_agent_document
    document = parse_agent_document(text)
    original = json.loads(captured.prompt.split('\nPACKAGE\n', 1)[1])
    if isinstance(document, dict) and isinstance(document.get('assessments'), list):
        for row in document['assessments']:
            if isinstance(row, dict) and row.get('contract_basis') == 'explicit_requirement':
                bound = canonical_requirement_reference(row.get('contract_reference'), original.get('explicit_requirements', []))
                if bound is None:
                    raise ValueError('requirement authority not supplied')
                row['contract_reference'] = bound
    parsed = captured.schema.model_validate(document)
    rows = [x.model_dump(mode='json') for x in parsed.assessments]
    original = json.loads(captured.prompt.split('\nPACKAGE\n', 1)[1])
    ids = [row['unit_id'] for row in rows]
    expected = [unit['unit_id'] for unit in original['units']]
    if len(ids) != len(set(ids)) or set(ids) != set(expected):
        raise ValueError('foreign, omitted or duplicate discovery identity')
    for row in rows:
        if row['unit_id'] not in row['evidence_refs']:
            raise ValueError('assessment requires its own admitted unit reference')
        if row['contract_basis'] == 'explicit_requirement' and canonical_requirement_reference(
                row['contract_reference'], original.get('explicit_requirements', [])) is None:
            raise ValueError('requirement authority not supplied')
    return {'raw_assessments': rows,
            'raw_hypotheses': [row for row in rows if row['hypothesis'] is not None],
            'final_verified_findings': None,
            'scope': 'raw discovery only; no final verification or publication'}


def _record_capture(captured, tools):
    from core.review.context_selection import ensure_retrieval
    retrieval = ensure_retrieval(tools)
    work = {k: v for k, v in vars(retrieval.budget).items()
            if isinstance(v, (int, float, str, bool)) and not k.startswith('_')}
    return CapturedDiscovery(captured.prompt, captured.schema, captured.cap, {
        'scope': 'first admitted discovery batch only; remaining batches not attempted',
        'retrieval_work': work, 'provider_requests': 0,
        'canonical_preparation_shared_by_all_arms': True,
    })


def capture_review(provider, snapshot):
    """Actual runtime intake/unit/bundle construction, stopped before first call.

    Trusted harness only. This function grants no filesystem isolation or source
    authentication to arbitrary CapturedDiscovery objects passed by callers.
    """
    from types import SimpleNamespace
    from core.runtime.review_runtime import ReviewRuntime
    from core.verification.diff_index import build_diff_index
    class CaptureAgent(BundleAgent):
        def run_result(self, bundle, tools=None):
            self.captured_tools = tools
            return super().run_result(bundle, tools)
        def _complete(self, prompt, response_schema=None, *, stage='discovery', max_tokens=1400):
            if stage != 'semantic_discovery':
                raise ValueError('expected canonical discovery')
            raise _Captured(prompt, response_schema, max_tokens)
    agent = CaptureAgent(discovery_protocol='semantic')
    diff = provider.diff(snapshot)
    ctx = SimpleNamespace(repo='', number=0, review_snapshot=snapshot, input_provider=provider,
                          full_diff=diff, files_changed=sorted(build_diff_index(diff).files), analysis_mode='model',
                          pr_base_sha=snapshot.base_sha, pr_head_sha=snapshot.head_sha)
    runtime = ReviewRuntime(agent=agent)
    try:
        runtime.run(ctx)
    except _Captured as captured:
        return _record_capture(captured, agent.captured_tools)
    raise ValueError('no native discovery request admitted; preserve unavailable')

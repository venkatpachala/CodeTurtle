"""Synthetic offline example using the production runtime and source verifier."""
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

SOURCE = '''class Envelope:
    """Compatibility contract: Construct Envelope(); call envelope.render() returns 'plain'."""
    def __init__(self):
        self.mode = None

    def render(self):
        registry = Registry()
        registry.add(value=self.mode)
        return registry.consume()

class Registry:
    def add(self, value):
        self.stored = value

    def consume(self):
        if self.stored is None:
            return 'plain'
        return 'encoded'
'''


def run_demo(directory, *, control=False):
    from core.input.snapshot import GitSnapshotProvider
    from core.agent.bundle_agent import BundleAgent
    from core.runtime.review_runtime import ReviewRuntime
    from core.review.preview import profile_settings

    repo = Path(directory)
    repo.mkdir()
    def git(*args):
        return subprocess.check_output(['git', '-c', 'core.hooksPath=/dev/null', '-C', str(repo), *args],
                                       stderr=subprocess.DEVNULL, timeout=10).decode().strip()
    git('init')
    git('config', 'user.name', 'CodeTurtle demo')
    git('config', 'user.email', 'demo@example.invalid')
    file = repo / 'app.py'
    file.write_text(SOURCE)
    git('add', 'app.py')
    git('commit', '-m', 'documented baseline')
    base = git('rev-parse', 'HEAD')
    after = SOURCE.replace('self.mode = None', 'self.mode = False')
    if control:
        after = after.replace("returns 'plain'.", "returns 'encoded'. Intentional compatibility change.")
    file.write_text(after)
    git('commit', '-am', 'change initialization')
    provider = GitSnapshotProvider(repo)
    snapshot = provider.resolve(base)

    def respond(prompt):
        packet = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
        if 'units' in packet:
            rows = []
            for unit in packet['units']:
                rows.append(dict(unit_id=unit['unit_id'], behavioral_delta='Scripted initialization change',
                    contract='Documented fresh object return', contract_basis='source_inference',
                    contract_reference='Class compatibility contract', outcome='potential_regression',
                    evidence_refs=[unit['unit_id']], missing_evidence=[], source_request=None,
                    hypothesis=dict(symbol='Envelope.__init__', trigger='Construct Envelope(); call envelope.render()',
                        expected=dict(kind='return_value', property='return', value="'plain'"),
                        suspected=dict(kind='return_value', property='return', value="'encoded'"))))
            return json.dumps(dict(assessments=rows))
        outcomes = {}
        for side, value in [('base', "'plain'"), ('head', "'encoded'")]:
            span = next(s for s in packet['source_spans'] if s['side'] == side
                        and s['start_line'] == s['end_line'] == 4)
            outcomes[side] = dict(kind='return_value', property='return', value=value, span_id=span['span_id'])
        return json.dumps(dict(conclusion='violation_supported', reason='Scripted demo proposal',
                               missing_evidence=[], **outcomes))

    with profile_settings('lexical'):
        result = ReviewRuntime(agent=BundleAgent(llm=respond, discovery_protocol='semantic'),
            rule_engine=lambda *args, **kwargs: []).run(SimpleNamespace(review_snapshot=snapshot,
            input_provider=provider, pr_base_sha=snapshot.base_sha, pr_head_sha=snapshot.head_sha,
            full_diff=provider.diff(snapshot), files_changed=['app.py']))
    result.provenance['demonstration'] = 'synthetic repository with scripted inference'
    return result

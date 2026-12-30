import json
from pathlib import Path
import subprocess

from typer.testing import CliRunner
from click import unstyle
from cli.main import app

runner = CliRunner()


def test_public_help_and_version():
    assert runner.invoke(app, ['--version']).exit_code == 0
    for command in ('review','doctor','demo','config','models'):
        assert runner.invoke(app, [command,'--help']).exit_code == 0


def test_demo_verifies_and_control_abstains(tmp_path):
    from core.review.demo import run_demo
    result = run_demo(tmp_path/'positive')
    assert len(result.product_findings) == 1
    assert result.finding_verifications[0].source_rule_id == 'python-cross-object-contract-v1'
    control = run_demo(tmp_path/'control', control=True)
    assert not control.product_findings and not control.advisories


def test_local_snapshot_keeps_index_and_working_files(tmp_path):
    from core.input.local_changes import capture
    def git(*args):
        return subprocess.check_output(['git','-C',str(tmp_path),*args]).decode().strip()
    git('init');git('config','user.name','fixture');git('config','user.email','fixture@example.invalid')
    file=tmp_path/'a.py';file.write_text('x = 1\n');git('add','.');git('commit','-m','baseline')
    file.write_text('x = 2\n');git('add','.');file.write_text('x = 3\n')
    index=(tmp_path/'.git/index').read_bytes()
    base, staged=capture(tmp_path,staged=True)
    _, working=capture(tmp_path,staged=False)
    assert git('show',staged+':a.py') == 'x = 2'
    assert git('show',working+':a.py') == 'x = 3'
    assert (tmp_path/'.git/index').read_bytes() == index
    assert file.read_text() == 'x = 3\n'


def test_hosted_admission_requires_explicit_cost(monkeypatch):
    monkeypatch.setenv('FORCE_COLOR', '1')
    result=runner.invoke(app,['review','--provider','openai'])
    assert result.exit_code == 2 and '--max-cost' in unstyle(result.output)


def test_snapshot_does_not_execute_repository_clean_filter(tmp_path):
    from core.input.local_changes import capture
    def git(*args):
        return subprocess.check_output(['git','-C',str(tmp_path),*args]).decode().strip()
    git('init');git('config','user.name','fixture');git('config','user.email','fixture@example.invalid')
    (tmp_path/'a.py').write_text('x = 1\n');git('add','.');git('commit','-m','baseline')
    marker=tmp_path/'filter-executed'
    git('config','filter.danger.clean',f'touch {marker}')
    (tmp_path/'.gitattributes').write_text('*.py filter=danger\n')
    (tmp_path/'a.py').write_text('x = 2\n')
    _, head=capture(tmp_path,staged=False)
    assert not marker.exists()
    assert git('show',head+':a.py')=='x = 2'


def test_init_preserves_malformed_existing_configuration(tmp_path, monkeypatch):
    monkeypatch.setenv('CODETURTLE_HOME', str(tmp_path))
    file=tmp_path/'config.toml'
    original='ollama_model = "unterminated\n'
    file.write_text(original)
    result=runner.invoke(app,['init','--non-interactive'])
    assert result.exit_code == 3
    assert file.read_text()==original


def test_invalid_local_inputs_have_controlled_errors(tmp_path):
    result=runner.invoke(app,['review','--staged','--repo',str(tmp_path)])
    assert result.exit_code == 3 and 'Review unavailable' in result.output
    result=runner.invoke(app,['review','--provider','openai','--max-cost','inf'])
    assert result.exit_code == 2 and 'finite' in result.output


def test_working_snapshot_from_subdirectory_includes_sibling_changes(tmp_path):
    from core.input.local_changes import capture

    def git(*args):
        return subprocess.check_output(['git', '-C', str(tmp_path), *args]).decode().strip()

    git('init')
    git('config', 'user.name', 'fixture')
    git('config', 'user.email', 'fixture@example.invalid')
    child = tmp_path / 'nested'
    child.mkdir()
    (child / 'child.py').write_text('value = 1\n')
    (tmp_path / 'root.py').write_text('value = 1\n')
    git('add', '.')
    git('commit', '-m', 'baseline')
    (child / 'child.py').write_text('value = 2\n')
    (tmp_path / 'root.py').write_text('value = 3\n')
    index = (tmp_path / '.git/index').read_bytes()
    _, head = capture(child, staged=False)
    assert git('show', head + ':nested/child.py') == 'value = 2'
    assert git('show', head + ':root.py') == 'value = 3'
    assert (tmp_path / '.git/index').read_bytes() == index


def test_committed_input_errors_have_controlled_exit(tmp_path):
    result = runner.invoke(app, ['review', '--repo', str(tmp_path)])
    assert result.exit_code == 3 and 'Review unavailable' in result.output
    subprocess.check_call(['git', 'init', str(tmp_path)])
    result = runner.invoke(app, ['review', '--repo', str(tmp_path), '--base', 'missing-revision'])
    assert result.exit_code == 3 and 'Review unavailable' in result.output


def test_local_capture_does_not_run_configured_fsmonitor(tmp_path):
    from core.input.local_changes import capture

    def git(*args):
        return subprocess.check_output(['git', '-C', str(tmp_path), *args]).decode().strip()
    git('init')
    git('config', 'user.name', 'fixture')
    git('config', 'user.email', 'fixture@example.invalid')
    (tmp_path / 'source.py').write_text('value = 1\n')
    git('add', '.')
    git('commit', '-m', 'baseline')
    marker = tmp_path / 'executed'
    hook = tmp_path / 'monitor'
    hook.write_text('#!/bin/sh\ntouch "' + str(marker) + '"\nprintf "token\\0"\n')
    hook.chmod(0o700)
    git('config', 'core.fsmonitor', str(hook))
    (tmp_path / 'source.py').write_text('value = 2\n')
    capture(tmp_path, staged=False)
    assert not marker.exists()

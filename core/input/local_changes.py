"""Capture tracked local changes using a private Git index and immutable tree."""
from pathlib import Path
import os
import subprocess
import shutil
import tempfile


def capture(repo, *, staged):
    repo = Path(repo).resolve()
    environment = {**os.environ, 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1',
                   'GIT_AUTHOR_NAME': 'CodeTurtle snapshot', 'GIT_AUTHOR_EMAIL': 'snapshot@example.invalid',
                   'GIT_COMMITTER_NAME': 'CodeTurtle snapshot', 'GIT_COMMITTER_EMAIL': 'snapshot@example.invalid'}
    def git(*args):
        return subprocess.check_output(['git', '-c', 'core.hooksPath=/dev/null', '-C', str(repo), *args],
                                       env=environment, stderr=subprocess.DEVNULL, timeout=30).decode().strip()
    base = git('rev-parse', 'HEAD')
    with tempfile.TemporaryDirectory(prefix='codeturtle-index-') as directory:
        original_index = Path(git('rev-parse', '--git-path', 'index'))
        if not original_index.is_absolute():
            original_index = repo / original_index
        environment['GIT_INDEX_FILE'] = str(Path(directory) / 'index')
        if staged:
            shutil.copyfile(original_index, environment['GIT_INDEX_FILE'])
            tree = git('write-tree')
        else:
            git('read-tree', 'HEAD')
            git('add', '--update', '--', '.')
            tree = git('write-tree')
        commit = git('commit-tree', tree, '-p', base, '-m', 'CodeTurtle tracked local snapshot')
    return base, commit

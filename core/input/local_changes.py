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
    def git(*args, input_bytes=None):
        return subprocess.check_output(['git', '-c', 'core.hooksPath=/dev/null', '-c', 'core.fsmonitor=false',
                                        '-C', str(repo), *args],
                                       input=input_bytes, env=environment, stderr=subprocess.DEVNULL,
                                       timeout=30).decode().strip()
    repo = Path(git('rev-parse', '--show-toplevel')).resolve()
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
            entries = git('ls-files', '--stage', '-z').split('\0')
            if len(entries) > 10001:
                raise ValueError('Local snapshot exceeds the 10,000 file limit.')
            used = 0
            for entry in entries:
                if not entry:
                    continue
                metadata, name = entry.split('\t', 1)
                mode, _, stage = metadata.split()
                if stage != '0' or mode == '160000':
                    raise ValueError('Unmerged entries and submodules require committed revision review.')
                path = repo / name
                if any(parent.is_symlink() for parent in path.parents if parent != repo and repo in parent.parents):
                    raise ValueError("A tracked parent directory is a symbolic link.")
                if path.is_symlink():
                    body = os.readlink(path).encode()
                    mode = '120000'
                elif path.is_file():
                    if path.stat().st_size > 2_000_000:
                        raise ValueError('Tracked local file exceeds the 2 MB snapshot limit.')
                    body = path.read_bytes()
                    mode = '100755' if path.stat().st_mode & 0o111 else '100644'
                elif not path.exists():
                    git('update-index', '--force-remove', '--', name)
                    continue
                else:
                    raise ValueError('Unsupported tracked local file.')
                used += len(body)
                if used > 32_000_000:
                    raise ValueError("Local snapshot exceeds the 32 MB source limit.")
                digest = git('hash-object', '-w', '--no-filters', '--stdin', input_bytes=body)
                git('update-index', '--add', '--cacheinfo', mode, digest, name)
            tree = git('write-tree')
        commit = git('commit-tree', tree, '-p', base, '-m', 'CodeTurtle tracked local snapshot')
    return base, commit

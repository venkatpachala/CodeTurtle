"""Cross-platform artifact bounds and handle ownership, with no target execution."""
import ctypes
import os
import sys
from types import SimpleNamespace

import pytest

from core.review.artifacts import read_bytes_bounded, read_json_bounded, _windows_open_no_follow


def test_native_regular_read_and_exact_limit(tmp_path):
    path = tmp_path / 'result.json'
    path.write_bytes(b'{"a":1}')
    assert read_bytes_bounded(path, limit=7) == b'{"a":1}'
    assert read_json_bounded(path) == {'a': 1}
    with pytest.raises(ValueError, match='limit'):
        read_bytes_bounded(path, limit=6)
    with pytest.raises((ValueError, OSError)):
        read_bytes_bounded(tmp_path)
    with pytest.raises(OSError):
        read_bytes_bounded(tmp_path / 'missing')


@pytest.mark.parametrize('limit', [-1, True, 1.5])
def test_invalid_limit_is_rejected_before_open(tmp_path, limit):
    with pytest.raises(ValueError, match='limit'):
        read_bytes_bounded(tmp_path / 'missing', limit=limit)


@pytest.mark.parametrize('failure', ['none', 'invalid', 'pipe', 'directory', 'reparse', 'metadata', 'conversion'])
def test_windows_no_follow_handle_contract(tmp_path, monkeypatch, failure):
    calls = []
    path = tmp_path / 'source'
    path.write_bytes(b'bounded')

    class Function:
        def __init__(self, impl):
            self.impl = impl
        def __call__(self, *args):
            return self.impl(*args)

    def create(name, access, share, security, disposition, flags, template):
        assert name == str(path)
        assert access == 0x80000000 and share == 5 and security is None
        assert disposition == 3 and flags == 0x00200000 | 0x02000000
        return ctypes.c_void_p(-1).value if failure == 'invalid' else 42

    def metadata(handle, kind, attrs, size):
        assert handle == 42 and kind == 9 and size > 0
        attrs._obj.FileAttributes = 0x400 if failure == 'reparse' else 0x10 if failure == 'directory' else 0
        return failure != 'metadata'

    kernel = SimpleNamespace(CreateFileW=Function(create),
        GetFileType=Function(lambda _: 3 if failure == 'pipe' else 1),
        GetFileInformationByHandleEx=Function(metadata), CloseHandle=Function(lambda h: calls.append(h)))
    monkeypatch.setattr(ctypes, 'WinDLL', lambda *a, **k: kernel, raising=False)
    monkeypatch.setattr(ctypes, 'get_last_error', lambda: 5, raising=False)
    monkeypatch.setattr(ctypes, 'WinError', lambda _: OSError('denied'), raising=False)
    monkeypatch.setattr(os, 'O_BINARY', getattr(os, 'O_BINARY', 0), raising=False)
    monkeypatch.setattr(os, 'O_NOINHERIT', getattr(os, 'O_NOINHERIT', 0), raising=False)
    def convert(handle, flags):
        assert handle == 42
        if failure == 'conversion':
            raise OSError('conversion failed')
        return os.open(path, os.O_RDONLY)
    monkeypatch.setitem(sys.modules, 'msvcrt', SimpleNamespace(open_osfhandle=convert))
    if failure == 'none':
        fd = _windows_open_no_follow(path)
        with os.fdopen(fd, 'rb') as stream:
            assert stream.read() == b'bounded'
        assert calls == []  # ownership passed to the CRT
    else:
        with pytest.raises((ValueError, OSError)):
            _windows_open_no_follow(path)
        assert calls == ([] if failure == 'invalid' else [42])

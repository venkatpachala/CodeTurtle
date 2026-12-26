"""Atomic, strict JSON artifact writes shared by CLI and evaluation."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any


def write_json_atomic(path: str | Path, payload: Any) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False)
    fd, temporary = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(encoded + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _windows_open_no_follow(path):
    """Open the final component itself and validate that same Windows handle.

    OPEN_REPARSE_POINT prevents following a symlink. FileAttributeTagInfo also
    rejects junctions and other reparse types before the handle becomes a fd.
    The CRT owns the handle only after open_osfhandle succeeds.
    """
    import ctypes
    from ctypes import wintypes
    import msvcrt

    class AttributeTag(ctypes.Structure):
        _fields_ = [('FileAttributes', wintypes.DWORD), ('ReparseTag', wintypes.DWORD)]

    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                  ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.GetFileType.argtypes = [wintypes.HANDLE]
    kernel.GetFileType.restype = wintypes.DWORD
    kernel.GetFileInformationByHandleEx.argtypes = [wintypes.HANDLE, ctypes.c_int,
                                                   ctypes.c_void_p, wintypes.DWORD]
    kernel.GetFileInformationByHandleEx.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    # Read-only, share reads/deletes, OPEN_EXISTING, OPEN_REPARSE_POINT and
    # BACKUP_SEMANTICS (directories can be opened and explicitly rejected).
    handle = kernel.CreateFileW(os.fsdecode(path), 0x80000000, 0x1 | 0x4, None,
                                3, 0x00200000 | 0x02000000, None)
    if handle is None or handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if kernel.GetFileType(handle) != 1:
            raise ValueError('artifact is not a disk file')
        attrs = AttributeTag()
        if not kernel.GetFileInformationByHandleEx(handle, 9, ctypes.byref(attrs), ctypes.sizeof(attrs)):
            raise ctypes.WinError(ctypes.get_last_error())
        if attrs.FileAttributes & (0x400 | 0x10):
            raise ValueError('artifact is a reparse point or directory')
        descriptor = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY | os.O_NOINHERIT)
    except BaseException:
        kernel.CloseHandle(handle)
        raise
    return descriptor


def read_bytes_bounded(path: str | Path, *, limit=16_000_000):
    """Fail closed on oversized/nonregular/symlinked persisted inputs."""
    import stat
    if type(limit) is not int or limit < 0:
        raise ValueError('nonnegative artifact read limit required')
    if hasattr(os, 'O_NOFOLLOW'):
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | getattr(os, 'O_NONBLOCK', 0))
    elif os.name == 'nt':
        descriptor = _windows_open_no_follow(path)
    else:
        raise ValueError('no-follow artifact reads unavailable')
    with os.fdopen(descriptor,'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):raise ValueError('artifact is not regular')
        raw=stream.read(limit+1)
    if len(raw)>limit:raise ValueError('artifact exceeds read limit')
    return raw


def read_json_bounded(path: str | Path, *, limit=16_000_000):
    raw=read_bytes_bounded(path,limit=limit)
    try:value=json.loads(raw)
    except RecursionError:raise ValueError('artifact nesting exceeds parser limits') from None
    pending=[(value,0)];nodes=0
    while pending:
        item,depth=pending.pop();nodes+=1
        if depth>64 or nodes>200000:raise ValueError('artifact structure exceeds limits')
        if isinstance(item,(dict,list)):
            if nodes+len(pending)+len(item)>200000:raise ValueError('artifact structure exceeds limits')
            pending.extend((v,depth+1) for v in (item.values() if isinstance(item,dict) else item))
    return value

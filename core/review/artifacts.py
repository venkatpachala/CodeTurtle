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


def read_bytes_bounded(path: str | Path, *, limit=16_000_000):
    """Fail closed on oversized/nonregular/symlinked persisted inputs."""
    import stat
    if not hasattr(os,'O_NOFOLLOW'):raise ValueError('no-follow artifact reads unavailable')
    descriptor=os.open(path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_NONBLOCK',0))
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

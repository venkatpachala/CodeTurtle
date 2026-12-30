"""Supervised local review worker: bounded child lifetime and crash recovery."""
from __future__ import annotations

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from core.review.checkpoints import reviewer_identity
from core.review.jobs import JobStore, LostLease, digest
from core.runtime.models import ReviewResult


def review_config() -> dict:
    from config import settings
    config = {"provider": settings.llm_backend,
            "model": (os.environ.get("OPENAI_MODEL") or settings.openai_model) if settings.llm_backend == "openai" else settings.ollama_model,
            "context_tokens": settings.ollama_context_tokens if settings.llm_backend == "ollama" else None,
            "context_character_limit": settings.context_character_limit,
            "openai_proof_character_limit": settings.openai_proof_character_limit,
            "proof_decomposition_enabled": settings.proof_decomposition_enabled,
            "retrieval_profile": settings.retrieval_profile,
            "rules": settings.rules_enabled, "verification": settings.verification_enabled,
            "endpoint_fingerprint": digest(settings.ollama_base_url) if settings.llm_backend == "ollama" else None}
    config.update({k: getattr(settings, k) for k in type(settings).model_fields
                   if k.startswith("retrieval_") or k in ("analysis_workers", "graphify_refresh_cache")})
    from core.repository_knowledge.retrieval_profile import retrieval_mode
    profile = retrieval_mode(settings)
    if profile in {'graph_assisted', 'graphify_codebase_memory', 'selective_graph'} and settings.graphify_snapshot_artifact_dir:
        config['snapshot_graph'] = {'profile':'optional-graphify-leads-v1',
                                    'artifact_root_hash':digest(str(Path(settings.graphify_snapshot_artifact_dir).expanduser().resolve()))}
    if profile in {'codebase_memory', 'graphify_codebase_memory', 'selective_graph'} and settings.codebase_memory_artifact_dir:
        config['snapshot_codebase_memory'] = {'profile': 'optional-codebase-memory-calls-v1',
            'artifact_root_hash': digest(str(Path(settings.codebase_memory_artifact_dir).expanduser().resolve()))}
    return config


def terminate_tree(process):
    """Reap owned worker and kill its private session, including exited leader."""
    if os.name == 'nt':
        if process.poll() is not None:return
        subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],capture_output=True,timeout=10)
    else:
        pid=getattr(process,'pid',None)
        if pid is None:return # Nonexecuting test transport.
        if pid==os.getpgrp():raise RuntimeError('refusing to signal worker host group')
        try:os.killpg(pid,signal.SIGTERM)
        except ProcessLookupError:pass
    try:process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        if os.name=='nt':process.kill()
    finally:
        if os.name!='nt':
            try:os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:pass
        process.wait(timeout=5)


def _validate(path: Path, payload: dict) -> dict:
    from core.review.artifacts import read_json_bounded
    result = ReviewResult.from_dict(read_json_bounded(path))
    from core.review.evidence_transport import authenticate_recorded_sources
    from core.review.contract import REVIEW_RESULT_SCHEMA_VERSION
    if result.schema_version != REVIEW_RESULT_SCHEMA_VERSION:
        raise ValueError("historical review cannot qualify current worker completion")
    from core.review.checkpoints import validate_reviewer_provenance
    validate_reviewer_provenance(result.provenance, payload['reviewer'])
    if result.target.repo or result.target.number:
        from core.input.preparation import validate_publication_input
        from core.input.snapshot import GitSnapshotProvider, ReviewSnapshot
        raw = result.provenance.get('input_snapshot') or {}
        snapshot = ReviewSnapshot.model_validate(raw)
        validate_publication_input(result, GitSnapshotProvider(snapshot.repository_identity).diff(snapshot))
    snapshot = result.provenance.get("input_snapshot") or {}
    if (result.target.base_sha != payload["base_sha"] or result.target.head_sha != payload["head_sha"]
            or snapshot.get("repository_identity") != payload["repo"] or snapshot.get("diff_sha256") != payload["diff_sha256"]):
        raise ValueError("review artifact differs from immutable queued input")
    authenticate_recorded_sources(result)
    return result.to_dict()


def work_once(store: JobStore, *, poll_seconds=0.25) -> dict | None:
    job = store.claim()
    if job is None:
        return None
    job_id, token, payload = job["id"], job["token"], job["payload"]
    root = store.path.parent/"artifacts"/job_id
    attempt = root/f"attempt-{job['attempt']}"
    output, log = attempt/"review.json", attempt/"worker.log"
    process = None
    try:
        root.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        root.mkdir(exist_ok=True,mode=0o700)
        attempt.mkdir(exist_ok=True,mode=0o700)
        if store.get(job_id)['cancelled']:return store.finish(job_id,token,error='cancelled')
        if payload["reviewer"] != reviewer_identity() or payload["review_config"] != review_config():
            raise ValueError("queued reviewer/configuration differs from worker")
        # Recover an atomically written completed artifact after a crash before DB commit.
        for prior in sorted(root.glob("attempt-*/review.json"), reverse=True):
            try:
                report = _validate(prior, payload)
                if report["health"]["status"] != "failed":
                    if payload['reviewer'] != reviewer_identity() or payload['review_config'] != review_config():
                        raise ValueError('reviewer/configuration changed during recovery')
                    return store.finish(job_id, token, artifact=str(prior), report=report)
            except (ValueError, KeyError, OSError):
                continue
        if payload['reviewer'] != reviewer_identity() or payload['review_config'] != review_config():
            raise ValueError('reviewer/configuration changed before child launch')
        command = [sys.executable, "-m", "cli.main", "review-local", "--repo", payload["repo"],
                   "--base", payload["base_sha"], "--head", payload["head_sha"], "--bundle-max", str(payload["bundle_max"]),
                   "--json-output", str(output), "--checkpoint-dir", str(root/"checkpoints")]
        if payload["static_only"]:
            command.append("--static-only")
        for key, flag in (("requirements", "--requirements"), ("previous", "--previous")):
            if payload.get(key) is not None:
                file = attempt/(key+".json")
                file.write_text(payload[key], encoding="utf-8")
                command.extend([flag, str(file)])
        if store.get(job_id)['cancelled']:return store.finish(job_id,token,error='cancelled')
        started, heartbeat = time.monotonic(), time.monotonic()
        with log.open("wb") as stream:
            process = subprocess.Popen(command, cwd=Path(__file__).resolve().parents[2], stdout=stream, stderr=subprocess.STDOUT,
                start_new_session=os.name != "nt", creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
            error = ""
            while process.poll() is None:
                if store.get(job_id)["cancelled"]:
                    error = "cancelled"
                elif time.monotonic()-started > payload["timeout_seconds"]:
                    error = "worker_deadline_exceeded"
                elif log.stat().st_size > 2_000_000:
                    error = "worker_log_limit"
                if error:
                    terminate_tree(process)
                    break
                if time.monotonic()-heartbeat > 5:
                    store.heartbeat(job_id, token)
                    heartbeat = time.monotonic()
                time.sleep(poll_seconds)
        if error or process.returncode:
            return store.finish(job_id, token, artifact=str(output) if output.exists() else "", error=error or "review_process_failed")
        report = _validate(output, payload)
        if payload["reviewer"] != reviewer_identity() or payload["review_config"] != review_config():
            raise ValueError("reviewer/configuration changed during the attempt")
        return store.finish(job_id, token, artifact=str(output), report=report,
                            error="analysis_failed" if report["health"]["status"] == "failed" else "")
    except LostLease:
        if process is not None:
            terminate_tree(process)
        raise
    except Exception as exc:
        if process is not None:
            terminate_tree(process)
        return store.finish(job_id, token, artifact=str(output) if output.exists() else '', error=type(exc).__name__)
    finally:
        if process is not None:terminate_tree(process)

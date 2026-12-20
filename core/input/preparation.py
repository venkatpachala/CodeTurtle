"""Prepare pinned PR comparison objects without changing the working tree."""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Callable

from core.input.snapshot import GitSnapshotProvider, InputError, ReviewSnapshot


def inventory_digest(snapshot: ReviewSnapshot, entries: list) -> str:
    return hashlib.sha256(json.dumps({"base_sha": snapshot.base_sha,
        "comparison_base_sha": snapshot.revision("base"), "head_sha": snapshot.head_sha,
        "entries": entries}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def admitted_scope(entries: list, patterns: list) -> dict:
    from core.ignore import is_ignored
    from core.change_units import unit_kind
    admitted, excluded = [], []
    for entry in entries:
        path = entry['path']
        if is_ignored(path, patterns):
            excluded.append({"path": path, "reason": "ignore_paths"})
        elif entry['binary'] and unit_kind(path) not in {'source', 'test'}:
            excluded.append({"path": path, "reason": "non_source_binary"})
        elif any(reason in entry['limitations'] for reason in ('unsupported_patch_path', 'unsupported_source_path')):
            excluded.append({"path": path, "reason": "unsupported_path"})
        else:
            admitted.append(path)
    return {"admitted_paths": admitted, "excluded": excluded, "ignore_paths": patterns}


def reconcile_inventory(entries: list, remote: dict | None) -> dict:
    if remote is None:
        return {"status": "unavailable", "reasons": ["remote_inventory_not_provided"]}
    reasons = list(remote.get('reasons', []))
    rows = remote.get('entries', [])
    paths = [row['path'] for row in rows]
    if len(paths) != len(set(paths)):
        reasons.append('duplicate_remote_paths')
    if remote.get('expected_count') is not None and remote['expected_count'] != len(rows):
        reasons.append('remote_count_mismatch')
    canonical = {row['path']: row for row in entries}
    if set(paths) != set(canonical):
        reasons.append('remote_git_path_mismatch')
    statuses = {'added': 'A', 'modified': 'M', 'removed': 'D', 'deleted': 'D', 'renamed': 'R', 'copied': 'C'}
    for row in rows:
        actual = canonical.get(row['path'])
        if actual is None:
            continue
        if statuses.get(row['status']) != actual['status']:
            reasons.append('remote_git_status_mismatch')
        if actual['status'] in {'R', 'C'} and row.get('previous_path') != actual['old_path']:
            reasons.append('remote_git_rename_mismatch')
        blob = row.get('blob')
        if blob and blob != actual['old_blob' if actual['status'] == 'D' else 'new_blob']:
            reasons.append('remote_git_blob_mismatch')
        for key in ('additions', 'deletions'):
            if row.get(key) is not None and actual.get(key) is not None and row[key] != actual[key]:
                reasons.append('remote_git_stats_mismatch')
    if remote.get('status') != 'complete':
        reasons.append('remote_acquisition_incomplete')
    return {"status": "matched" if not reasons else "incomplete" if remote.get('status') != 'complete' else "conflict",
            "reasons": sorted(set(reasons)), "expected_count": remote.get('expected_count'), "observed_count": len(rows)}


def preparation_gaps(report: dict) -> list[dict]:
    gaps = [{'stage': 'input_reconciliation', 'reason': reason}
            for reason in report['reconciliation']['reasons']]
    for entry in report['inventory']:
        if entry['path'] in report['scope']['admitted_paths'] and entry['limitations']:
            gaps.append({'file': entry['path'], 'reason': 'unsupported_change', 'limitations': entry['limitations']})
    gaps.extend({'file': e['path'], 'reason': e['reason']} for e in report['scope']['excluded']
                if e['reason'] not in {'ignore_paths', 'non_source_binary'})
    return gaps


def validate_prepared_input(provider, snapshot, report, diff, paths, patterns):
    """Reauthenticate both canonical input and the configuration-bound selection."""
    entries = provider.change_inventory(snapshot)
    config = report.get('preparation_config')
    if (not isinstance(config, dict) or config.get('ignore_paths') != patterns
            or config.get('remote_target') != report.get('remote_target')
            or config.get('api_diff_sha256') != report.get('api_diff_sha256')
            or config.get('remote_inventory_sha256') != hashlib.sha256(json.dumps(report.get('remote_inventory'), sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            or hashlib.sha256(json.dumps(config, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest() != snapshot.config_sha256):
        raise InputError('prepared scope configuration differs from snapshot')
    if (report.get('status') != 'ready' or provider.diff(snapshot) != diff or hashlib.sha256(diff.encode()).hexdigest() != snapshot.diff_sha256
            or report.get('review_diff_sha256') != snapshot.diff_sha256
            or report.get('inventory_sha256') != inventory_digest(snapshot, entries)
            or report.get('inventory') != entries or report.get('snapshot_id') != snapshot.id
            or report.get('scope') != admitted_scope(entries, patterns)
            or paths != report['scope']['admitted_paths']):
        raise InputError('canonical PR inventory/diff/scope differs from pinned input')
    if report.get('reconciliation') != reconcile_inventory(entries, report.get('remote_inventory')):
        raise InputError('remote acquisition summary differs from captured inventory')


def validate_publication_input(result, full_diff: str):
    """Consumer guard: optional/missing markers cannot downgrade a remote target."""
    report = result.provenance.get('source_preparation') or {}
    raw = result.provenance.get('input_snapshot')
    if not isinstance(raw, dict):
        raise ValueError('remote input requires canonical revalidation')
    snapshot = ReviewSnapshot.model_validate(raw)
    target = report.get('remote_target') or {}
    if (report.get('status') != 'ready' or snapshot.base_sha != result.target.base_sha
            or snapshot.head_sha != result.target.head_sha or snapshot.revision('base') != (result.target.comparison_base_sha or result.target.base_sha)
            or target != {'repo': result.target.repo, 'number': result.target.number,
                          'base_sha': result.target.base_sha, 'head_sha': result.target.head_sha}
            or report.get('review_diff_sha256') != result.target.diff_sha256
            or snapshot.diff_sha256 != result.target.diff_sha256
            or report.get('snapshot_id') != snapshot.id
            or report.get('inventory_sha256') != inventory_digest(snapshot, report.get('inventory', []))):
        raise ValueError('remote canonical input binding missing or inconsistent')
    scope = report.get('scope')
    if not isinstance(scope, dict) or scope != admitted_scope(report['inventory'], scope.get('ignore_paths', [])):
        raise ValueError('remote admitted scope binding invalid')
    if not isinstance(report.get('remote_inventory'), dict) or report.get('reconciliation') != reconcile_inventory(report['inventory'], report['remote_inventory']):
        raise ValueError('remote acquisition reconciliation missing or inconsistent')
    if preparation_gaps(report) and (result.health.status == 'completed' or result.approval_eligible):
        raise ValueError('incomplete acquisition cannot claim complete approval')
    try:
        provider = GitSnapshotProvider(snapshot.repository_identity)
        validate_prepared_input(provider, snapshot, report, full_diff,
            scope['admitted_paths'], scope['ignore_paths'])
        from core.review.evidence_transport import authenticate_recorded_sources
        authenticate_recorded_sources(result,snapshot=snapshot,provider=provider,
            verification_ids={f.verification_id for f in result.product_findings})

    except (InputError, OSError) as exc:
        raise ValueError('remote input requires pinned Git revalidation') from exc


def prepare_pr_snapshot(
    root: str | Path, base_sha: str, head_sha: str, review_diff: str, *,
    timeout_seconds: float = 90, depths: tuple[int, ...] = (32, 128, 512),
    run: Callable | None = None,
    remote_inventory: dict | None = None, ignore_paths: list | None = None,
    remote_target: dict | None = None,
) -> tuple[GitSnapshotProvider, ReviewSnapshot, dict]:
    """Try local objects first, then at most three finite-depth fetches.

    No branch name is trusted and no checkout/reset/unshallow is performed.
    Source BASE is the merge base; the target tip remains separately identified.
    Unavailable history is an input limitation, never an empty/clean comparison.
    """
    if not all(re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", sha) for sha in (base_sha, head_sha)):
        raise InputError("PR preparation requires complete commit hashes")
    if timeout_seconds <= 0 or not depths or any(depth < 1 or depth > 2048 for depth in depths) or len(depths) > 3:
        raise ValueError("invalid PR history preparation limits")
    from core.workspace import _run_default
    run = run or _run_default
    deadline = time.monotonic() + timeout_seconds
    provider = GitSnapshotProvider(root, timeout_seconds=min(15, timeout_seconds))
    config = {"api_diff_sha256": hashlib.sha256(review_diff.encode()).hexdigest(),
              "remote_inventory_sha256": hashlib.sha256(json.dumps(remote_inventory, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
              "remote_target": remote_target,
              "preparation_version": "pinned-history-v2", "ignore_paths": list(ignore_paths or [])}
    attempted: list[int] = []
    for depth in (None, *depths):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        if depth is not None:
            attempted.append(depth)
            try:
                run(["git", "-C", str(root), "fetch", "--no-tags", "--no-recurse-submodules",
                     "--depth", str(depth), "origin", base_sha, head_sha],
                    check=True, capture_output=True, timeout=remaining)
            except Exception:
                # Do not leak remote authentication output or invent a BASE.
                continue
        if deadline <= time.monotonic():
            break
        # resolve performs at most four Git commands; reserve their total time.
        provider.timeout_seconds = min(15, (deadline - time.monotonic()) / 5)
        try:
            snapshot = provider.resolve(base_sha, head_sha, comparison="merge_base", config=config)
        except InputError as exc:
            if 'exceeded input byte budget' in str(exc):
                raise
            continue
        # Additional bounded metadata commands share the original preparation deadline.
        provider.timeout_seconds = min(15, max(.001, (deadline - time.monotonic()) / 4))
        canonical = provider.diff(snapshot)
        if hashlib.sha256(canonical.encode()).hexdigest() != snapshot.diff_sha256:
            raise InputError('canonical diff encoding is unsupported')
        entries = provider.change_inventory(snapshot)
        if time.monotonic() >= deadline:
            raise InputError('pinned inventory preparation deadline exceeded')
        return provider, snapshot, {
            "status": "ready", "attempted_fetch_depths": attempted,
            "snapshot_id": snapshot.id, "review_diff_sha256": snapshot.diff_sha256,
            "api_diff_sha256": config["api_diff_sha256"],
            "preparation_config": config,
            "remote_target": remote_target,
            "comparison_base_sha": snapshot.revision("base"),
            "inventory": entries, "inventory_sha256": inventory_digest(snapshot, entries),
            "scope": admitted_scope(entries, list(ignore_paths or [])),
            "remote_inventory": remote_inventory, "reconciliation": reconcile_inventory(entries, remote_inventory),
        }
    raise InputError("pinned PR comparison unavailable within bounded history preparation")

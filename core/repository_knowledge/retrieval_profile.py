"""Explicit retrieval profile for the vNext snapshot review path.

auto preserves the previous switch: graph leads only when Graphify is enabled
and a snapshot artifact directory is configured. lexical forces the lexical
control. graph_assisted requests authenticated snapshot artifacts and does not
treat a missing graph as proof that no callers exist.
"""
from __future__ import annotations


def retrieval_mode(settings) -> str:
    profile = str(getattr(settings, "retrieval_profile", "auto") or "auto")
    if profile == "combined":
        return "graph_assisted"
    if profile == "auto":
        if getattr(settings, "graphify_enabled", False) and str(getattr(settings, "graphify_snapshot_artifact_dir", "") or "").strip():
            return "graph_assisted"
        return "lexical"
    if profile in {"lexical", "graph_assisted", "codebase_memory", "graphify_codebase_memory", "selective_graph"}:
        return profile
    raise ValueError("unknown retrieval profile")


def development_budget(settings):
    """Canonical per-review limits. Legacy standalone probes keep fixed caps."""
    from core.repository_knowledge.snapshot_graph import RetrievalBudget
    fields = ('queries', 'spans', 'characters', 'graph_depth')
    initial, maximum = (tuple(getattr(settings, f'retrieval_{tier}_{name}') for name in fields)
                        for tier in ('initial', 'max'))
    if any(start > cap for start, cap in zip(initial, maximum)):
        raise ValueError('retrieval initial limits exceed maxima')
    return RetrievalBudget(max_queries=initial[0], max_spans=initial[1], max_chars=initial[2],
                           graph_depth=initial[3], ceilings=maximum)


def graph_deadline(budget):
    """One shared wall deadline. Two parallel workers can spend at most half
    of the remaining active allowance, leaving the rest for source retrieval.
    """
    import time
    now = time.monotonic()
    return min(budget.deadline(), now + budget.remaining() / 4)


def readiness(graph, snapshot, required, setup_error=None):
    """Check the retained indexed objects themselves, not a second cache lookup."""
    members = getattr(graph, 'members', None)
    if members is not None:
        providers = {name: readiness(member, snapshot, required) for name, member in members.items()}
        failures = {f'{name}/{side}': code for name, result in providers.items()
                    for side, code in result['failures'].items()}
        artifacts = {f'{name}/{side}': identity for name, result in providers.items()
                     for side, identity in result['artifacts'].items()}
        return dict(required=required, artifacts=artifacts, failures=failures, providers=providers,
                    snapshot_id=snapshot.id if snapshot else None,
                    status=('ready' if not failures else 'GRAPH_TREATMENT_UNAVAILABLE' if required else 'degraded'))
    failed, accepted = {}, {}
    for side in ('base', 'head'):
        record = graph.availability.get(side, {}) if graph is not None else {}
        indexed = graph._sides.get(side) if graph is not None else None
        if (indexed and record.get('status') == 'loaded'
                and record.get('revision_sha') == snapshot.revision(side)
                and record.get('artifact_id') == indexed[0].id
                and indexed[0].manifest['snapshot_id'] == snapshot.source_id
                and indexed[0].manifest['side'] == side
                and indexed[0].manifest['revision'] == snapshot.revision(side)):
            accepted[side] = indexed[0].id
        else:
            failed[side] = record.get('code') or setup_error or 'GRAPH_SOURCE_UNAVAILABLE'
    return dict(required=required, artifacts=accepted, failures=failed,
                snapshot_id=snapshot.id if snapshot else None,
                status=('ready' if not failed else 'GRAPH_TREATMENT_UNAVAILABLE' if required else 'degraded'))

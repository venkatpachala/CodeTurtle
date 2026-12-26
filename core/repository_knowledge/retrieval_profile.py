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
    if profile in {"lexical", "graph_assisted"}:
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

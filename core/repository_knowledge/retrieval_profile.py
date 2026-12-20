"""Explicit retrieval profile for the vNext snapshot review path.

auto preserves the previous switch: graph leads only when Graphify is enabled
and a snapshot artifact directory is configured. lexical forces the lexical
control. graph_assisted requests authenticated snapshot artifacts and does not
treat a missing graph as proof that no callers exist.
"""
from __future__ import annotations


def retrieval_mode(settings) -> str:
    profile = str(getattr(settings, "retrieval_profile", "auto") or "auto")
    if profile == "auto":
        if getattr(settings, "graphify_enabled", False) and str(getattr(settings, "graphify_snapshot_artifact_dir", "") or "").strip():
            return "graph_assisted"
        return "lexical"
    if profile in {"lexical", "graph_assisted"}:
        return profile
    raise ValueError("unknown retrieval profile")

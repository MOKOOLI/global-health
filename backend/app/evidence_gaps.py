"""Declared-scope evidence coverage and research-gap assessment.

This module measures only coverage of a caller-supplied scope. It does not infer
disease absence, treatment effects, study quality, or scientific truth.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import re
import unicodedata

from app.evidence_graph import (
    EvidenceGraph,
    EvidenceKind,
    EvidencePolarity,
    NodeKind,
    graph_digest,
    normalize_claim_key,
    validate_graph,
)


class CoverageStatus(str, Enum):
    NO_EVIDENCE_IDENTIFIED = "no_evidence_identified"
    SYNTHETIC_ONLY = "synthetic_only"
    SUPPORT_ONLY = "support_only"
    REFUTATION_ONLY = "refutation_only"
    MIXED_POLARITY = "mixed_polarity"
    NEUTRAL_ONLY = "neutral_only"


@dataclass(frozen=True, slots=True)
class ScopeCell:
    claim_key: str
    population: str
    geography: str
    period: str
    outcome: str
    measure: str
    unit: str


@dataclass(frozen=True, slots=True)
class CoverageCell:
    scope: ScopeCell
    status: CoverageStatus
    evidence_ids: tuple[str, ...]
    synthetic_evidence_ids: tuple[str, ...]
    source_ids: tuple[str, ...]
    evidence_kind_counts: tuple[tuple[str, int], ...]
    polarity_counts: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class EvidenceGapReport:
    graph_sha256: str
    scope_sha256: str
    report_sha256: str
    cells: tuple[CoverageCell, ...]
    total_scope_cells: int
    covered_scope_cells: int
    uncovered_scope_cells: int
    coverage_fraction: float
    unique_evidence_count: int
    synthetic_evidence_count: int
    unique_source_count: int
    interpretation_limit: str


_SCOPE_FIELDS = (
    "claim_key", "population", "geography", "period", "outcome", "measure", "unit",
)
_MAX_FIELD = 300
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_INTERPRETATION_LIMIT = (
    "Coverage applies only to the caller-declared scope and supplied graph snapshot. "
    "No evidence identified does not imply absence of disease, exposure, association, "
    "or effect. Polarity is declared metadata, not an inferred scientific verdict."
)


def _normalize_dimension(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > _MAX_FIELD:
        raise ValueError(f"{field} must be a non-empty string of at most {_MAX_FIELD} characters")
    normalized = unicodedata.normalize("NFKC", value).casefold()
    normalized = re.sub(r"\\s+", " ", normalized).strip()
    if not normalized:
        raise ValueError(f"{field} must not normalize to an empty value")
    return normalized


def _scope_key(cell: ScopeCell) -> tuple[str, ...]:
    if not isinstance(cell, ScopeCell):
        raise ValueError("scope entries must be ScopeCell instances")
    return (
        normalize_claim_key(cell.claim_key),
        *(_normalize_dimension(getattr(cell, field), field) for field in _SCOPE_FIELDS[1:]),
    )


def _node_scope_key(node) -> tuple[str, ...] | None:
    values = (
        node.claim_key, node.population, node.geography, node.period,
        node.outcome, node.measure, node.unit,
    )
    if any(value is None for value in values):
        return None
    try:
        return (
            normalize_claim_key(node.claim_key),
            *(_normalize_dimension(value, field) for value, field in zip(values[1:], _SCOPE_FIELDS[1:])),
        )
    except ValueError:
        return None


def _canonical_sha(payload: object) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _scope_payload(key: tuple[str, ...]) -> dict[str, str]:
    return dict(zip(_SCOPE_FIELDS, key))


def build_evidence_gap_report(
    graph: EvidenceGraph,
    declared_scope: tuple[ScopeCell, ...] | list[ScopeCell],
) -> EvidenceGapReport:
    """Measure non-synthetic evidence coverage against an explicit scope manifest."""
    validate_graph(graph)
    if isinstance(declared_scope, (str, bytes)):
        raise ValueError("declared_scope must be a sequence of ScopeCell entries")
    try:
        scope = tuple(declared_scope)
    except TypeError as exc:
        raise ValueError("declared_scope must be iterable") from exc
    if not scope:
        raise ValueError("declared_scope must contain at least one cell")

    keyed_scope: list[tuple[tuple[str, ...], ScopeCell]] = []
    seen: set[tuple[str, ...]] = set()
    for cell in scope:
        key = _scope_key(cell)
        if key in seen:
            raise ValueError("duplicate declared scope cell")
        seen.add(key)
        keyed_scope.append((key, cell))

    observed: dict[tuple[str, ...], list] = {}
    synthetic: dict[tuple[str, ...], list] = {}
    for node in graph.nodes:
        if node.kind != NodeKind.EVIDENCE:
            continue
        key = _node_scope_key(node)
        if key is None or key not in seen:
            continue
        target = synthetic if node.evidence_kind == EvidenceKind.SYNTHETIC else observed
        target.setdefault(key, []).append(node)

    graph_hash = graph_digest(graph)
    scope_hash = _canonical_sha([_scope_payload(key) for key, _ in sorted(keyed_scope, key=lambda item: item[0])])
    coverage_cells: list[CoverageCell] = []
    all_evidence_ids: set[str] = set()
    all_synthetic_ids: set[str] = set()
    all_source_ids: set[str] = set()
    covered = 0

    for key, declared in sorted(keyed_scope, key=lambda item: item[0]):
        matches = sorted(observed.get(key, ()), key=lambda node: node.node_id)
        synthetic_matches = sorted(synthetic.get(key, ()), key=lambda node: node.node_id)
        evidence_ids = tuple(node.node_id for node in matches)
        synthetic_ids = tuple(node.node_id for node in synthetic_matches)
        source_ids = tuple(sorted({node.source_id for node in matches if node.source_id}))
        kind_counts: dict[str, int] = {}
        polarity_counts: dict[str, int] = {}
        for node in matches:
            kind_counts[node.evidence_kind.value] = kind_counts.get(node.evidence_kind.value, 0) + 1
            polarity_counts[node.polarity.value] = polarity_counts.get(node.polarity.value, 0) + 1

        if not matches:
            status = CoverageStatus.SYNTHETIC_ONLY if synthetic_matches else CoverageStatus.NO_EVIDENCE_IDENTIFIED
        elif polarity_counts.get(EvidencePolarity.SUPPORTS.value, 0) and polarity_counts.get(EvidencePolarity.REFUTES.value, 0):
            status = CoverageStatus.MIXED_POLARITY
        elif polarity_counts.get(EvidencePolarity.SUPPORTS.value, 0):
            status = CoverageStatus.SUPPORT_ONLY
        elif polarity_counts.get(EvidencePolarity.REFUTES.value, 0):
            status = CoverageStatus.REFUTATION_ONLY
        else:
            status = CoverageStatus.NEUTRAL_ONLY

        if matches:
            covered += 1
        all_evidence_ids.update(evidence_ids)
        all_synthetic_ids.update(synthetic_ids)
        all_source_ids.update(source_ids)
        coverage_cells.append(CoverageCell(
            scope=declared,
            status=status,
            evidence_ids=evidence_ids,
            synthetic_evidence_ids=synthetic_ids,
            source_ids=source_ids,
            evidence_kind_counts=tuple(sorted(kind_counts.items())),
            polarity_counts=tuple(sorted(polarity_counts.items())),
        ))

    cell_payload = [{
        "scope": _scope_payload(_scope_key(cell.scope)),
        "status": cell.status.value,
        "evidence_ids": cell.evidence_ids,
        "synthetic_evidence_ids": cell.synthetic_evidence_ids,
        "source_ids": cell.source_ids,
        "evidence_kind_counts": cell.evidence_kind_counts,
        "polarity_counts": cell.polarity_counts,
    } for cell in coverage_cells]
    report_payload = {
        "graph_sha256": graph_hash,
        "scope_sha256": scope_hash,
        "cells": cell_payload,
        "total_scope_cells": len(scope),
        "covered_scope_cells": covered,
        "uncovered_scope_cells": len(scope) - covered,
        "unique_evidence_count": len(all_evidence_ids),
        "synthetic_evidence_count": len(all_synthetic_ids),
        "unique_source_count": len(all_source_ids),
        "interpretation_limit": _INTERPRETATION_LIMIT,
    }
    return EvidenceGapReport(
        graph_sha256=graph_hash,
        scope_sha256=scope_hash,
        report_sha256=_canonical_sha(report_payload),
        cells=tuple(coverage_cells),
        total_scope_cells=len(scope),
        covered_scope_cells=covered,
        uncovered_scope_cells=len(scope) - covered,
        coverage_fraction=covered / len(scope),
        unique_evidence_count=len(all_evidence_ids),
        synthetic_evidence_count=len(all_synthetic_ids),
        unique_source_count=len(all_source_ids),
        interpretation_limit=_INTERPRETATION_LIMIT,
    )

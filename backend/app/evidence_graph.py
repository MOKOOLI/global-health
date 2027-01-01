"""Typed evidence graph primitives with conservative conflict discovery.

Conflict candidates are review prompts, never automatic scientific verdicts.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import re
import unicodedata
from typing import Iterable


class NodeKind(str, Enum):
    CLAIM = "claim"
    EVIDENCE = "evidence"
    SOURCE = "source"
    DATASET = "dataset"
    METHODOLOGY = "methodology"
    RESULT = "result"


class EdgeKind(str, Enum):
    SUPPORTS = "supports"
    REFUTES = "refutes"
    QUALIFIES = "qualifies"
    DERIVED_FROM = "derived_from"
    REPORTED_BY = "reported_by"
    USES_DATASET = "uses_dataset"
    USES_METHODOLOGY = "uses_methodology"
    PRODUCES = "produces"


class EvidencePolarity(str, Enum):
    SUPPORTS = "supports"
    REFUTES = "refutes"
    NEUTRAL = "neutral"


class EvidenceKind(str, Enum):
    REPORTED = "reported"
    ESTIMATED = "estimated"
    MODELLED = "modelled"
    SYNTHETIC = "synthetic"


@dataclass(frozen=True, slots=True)
class GraphNode:
    node_id: str
    kind: NodeKind
    content_digest: str
    label: str
    evidence_kind: EvidenceKind | None = None
    source_id: str | None = None
    dataset_digest: str | None = None
    methodology_digest: str | None = None
    claim_key: str | None = None
    population: str | None = None
    geography: str | None = None
    period: str | None = None
    outcome: str | None = None
    measure: str | None = None
    unit: str | None = None
    polarity: EvidencePolarity | None = None


@dataclass(frozen=True, slots=True)
class GraphEdge:
    edge_id: str
    from_id: str
    to_id: str
    kind: EdgeKind
    rationale_code: str


@dataclass(frozen=True, slots=True)
class EvidenceGraph:
    nodes: tuple[GraphNode, ...] = ()
    edges: tuple[GraphEdge, ...] = ()


@dataclass(frozen=True, slots=True)
class ConflictCandidate:
    claim_key: str
    supporting_evidence_ids: tuple[str, ...]
    refuting_evidence_ids: tuple[str, ...]
    context: tuple[str, str, str, str, str, str]
    review_required: bool = True
    explanation: str = "Opposing evidence polarity in a matching declared context; expert review required."


_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_SHA = re.compile(r"^[0-9a-f]{64}$")
_REASON = frozenset({
    "direct_evidence_link", "source_provenance", "dataset_provenance",
    "methodology_provenance", "analysis_output", "contextual_qualification",
})


def normalize_claim_key(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise ValueError("claim key must be a non-empty string of at most 500 characters")
    normalized = unicodedata.normalize("NFKC", value).casefold()
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def _valid_optional(value: str | None, field: str, limit: int = 200) -> None:
    if value is not None and (
        not isinstance(value, str) or not value.strip() or len(value) > limit
    ):
        raise ValueError(f"{field} must be a non-empty string of at most {limit} characters")


def _validate_node(node: GraphNode) -> None:
    if not isinstance(node, GraphNode) or not _ID.fullmatch(node.node_id):
        raise ValueError("invalid graph node")
    if not isinstance(node.kind, NodeKind):
        raise ValueError("invalid node kind")
    if not isinstance(node.content_digest, str) or not _SHA.fullmatch(node.content_digest):
        raise ValueError("content_digest must be a lowercase SHA-256 digest")
    _valid_optional(node.label, "label", 300)
    if node.kind == NodeKind.EVIDENCE:
        if not isinstance(node.evidence_kind, EvidenceKind):
            raise ValueError("evidence nodes require evidence_kind")
        if not isinstance(node.polarity, EvidencePolarity):
            raise ValueError("evidence nodes require polarity")
        for field in ("source_id", "claim_key", "population", "geography", "period", "outcome", "measure", "unit"):
            _valid_optional(getattr(node, field), field, 300)
        if node.claim_key is None:
            raise ValueError("evidence nodes require claim_key")
        if node.source_id is None:
            raise ValueError("evidence nodes require source_id")
        normalize_claim_key(node.claim_key)
        if node.evidence_kind == EvidenceKind.SYNTHETIC and node.polarity != EvidencePolarity.NEUTRAL:
            raise ValueError("synthetic evidence cannot support or refute real-world claims")
    else:
        if node.evidence_kind is not None or node.polarity is not None:
            raise ValueError("evidence-specific fields are only valid on evidence nodes")
    for field in ("dataset_digest", "methodology_digest"):
        value = getattr(node, field)
        if value is not None and (not isinstance(value, str) or not _SHA.fullmatch(value)):
            raise ValueError(f"{field} must be a lowercase SHA-256 digest")


def _edge_allowed(edge: GraphEdge, nodes: dict[str, GraphNode]) -> None:
    if not isinstance(edge, GraphEdge) or not _ID.fullmatch(edge.edge_id):
        raise ValueError("invalid graph edge")
    if not isinstance(edge.kind, EdgeKind):
        raise ValueError("invalid edge kind")
    if not isinstance(edge.from_id, str) or not isinstance(edge.to_id, str):
        raise ValueError("edge endpoints must be node IDs")
    if edge.from_id not in nodes or edge.to_id not in nodes:
        raise ValueError("edge references an unknown node")
    if edge.from_id == edge.to_id:
        raise ValueError("self-referential edges are not allowed")
    if edge.rationale_code not in _REASON:
        raise ValueError("invalid edge rationale")
    a, b = nodes[edge.from_id], nodes[edge.to_id]
    valid = {
        EdgeKind.SUPPORTS: a.kind == NodeKind.EVIDENCE and b.kind == NodeKind.CLAIM,
        EdgeKind.REFUTES: a.kind == NodeKind.EVIDENCE and b.kind == NodeKind.CLAIM,
        EdgeKind.QUALIFIES: a.kind == NodeKind.EVIDENCE and b.kind == NodeKind.CLAIM,
        EdgeKind.DERIVED_FROM: a.kind in {NodeKind.RESULT, NodeKind.EVIDENCE} and b.kind in {
            NodeKind.EVIDENCE, NodeKind.DATASET, NodeKind.METHODOLOGY, NodeKind.RESULT
        },
        EdgeKind.REPORTED_BY: a.kind == NodeKind.EVIDENCE and b.kind == NodeKind.SOURCE,
        EdgeKind.USES_DATASET: a.kind in {NodeKind.EVIDENCE, NodeKind.RESULT} and b.kind == NodeKind.DATASET,
        EdgeKind.USES_METHODOLOGY: a.kind in {NodeKind.EVIDENCE, NodeKind.RESULT} and b.kind == NodeKind.METHODOLOGY,
        EdgeKind.PRODUCES: a.kind == NodeKind.METHODOLOGY and b.kind == NodeKind.RESULT,
    }[edge.kind]
    if not valid:
        raise ValueError(f"edge kind {edge.kind.value} is incompatible with endpoint types")
    if edge.kind == EdgeKind.SUPPORTS and a.polarity != EvidencePolarity.SUPPORTS:
        raise ValueError("supports edge requires supporting evidence polarity")
    if edge.kind == EdgeKind.REFUTES and a.polarity != EvidencePolarity.REFUTES:
        raise ValueError("refutes edge requires refuting evidence polarity")
    if edge.kind == EdgeKind.QUALIFIES and a.polarity != EvidencePolarity.NEUTRAL:
        raise ValueError("qualifies edge requires neutral evidence polarity")


def _has_cycle(edges: tuple[GraphEdge, ...]) -> bool:
    adjacency: dict[str, list[str]] = {}
    for edge in edges:
        if edge.kind == EdgeKind.DERIVED_FROM:
            adjacency.setdefault(edge.from_id, []).append(edge.to_id)
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str) -> bool:
        if node in visiting:
            return True
        if node in visited:
            return False
        visiting.add(node)
        for child in adjacency.get(node, ()):
            if visit(child):
                return True
        visiting.remove(node)
        visited.add(node)
        return False

    return any(visit(node) for node in adjacency)


def validate_graph(graph: EvidenceGraph) -> EvidenceGraph:
    if not isinstance(graph, EvidenceGraph):
        raise ValueError("graph must be EvidenceGraph")
    nodes: dict[str, GraphNode] = {}
    for node in graph.nodes:
        _validate_node(node)
        if node.node_id in nodes:
            raise ValueError("duplicate node_id")
        nodes[node.node_id] = node
    edge_ids: set[str] = set()
    for edge in graph.edges:
        _edge_allowed(edge, nodes)
        if edge.edge_id in edge_ids:
            raise ValueError("duplicate edge_id")
        edge_ids.add(edge.edge_id)
    if _has_cycle(graph.edges):
        raise ValueError("derived_from relationships must be acyclic")
    return graph


def add_node(graph: EvidenceGraph, node: GraphNode) -> EvidenceGraph:
    validate_graph(graph)
    _validate_node(node)
    if any(existing.node_id == node.node_id for existing in graph.nodes):
        raise ValueError("duplicate node_id")
    return validate_graph(EvidenceGraph((*graph.nodes, node), graph.edges))


def add_edge(graph: EvidenceGraph, edge: GraphEdge) -> EvidenceGraph:
    validate_graph(graph)
    nodes = {node.node_id: node for node in graph.nodes}
    _edge_allowed(edge, nodes)
    if any(existing.edge_id == edge.edge_id for existing in graph.edges):
        raise ValueError("duplicate edge_id")
    return validate_graph(EvidenceGraph(graph.nodes, (*graph.edges, edge)))


def graph_digest(graph: EvidenceGraph) -> str:
    validate_graph(graph)
    payload = {
        "nodes": [
            {
                "node_id": n.node_id, "kind": n.kind.value, "content_digest": n.content_digest,
                "label": n.label, "evidence_kind": n.evidence_kind.value if n.evidence_kind else None,
                "source_id": n.source_id, "dataset_digest": n.dataset_digest,
                "methodology_digest": n.methodology_digest, "claim_key": n.claim_key,
                "population": n.population, "geography": n.geography, "period": n.period,
                "outcome": n.outcome, "measure": n.measure, "unit": n.unit,
                "polarity": n.polarity.value if n.polarity else None,
            } for n in sorted(graph.nodes, key=lambda x: x.node_id)
        ],
        "edges": [
            {"edge_id": e.edge_id, "from_id": e.from_id, "to_id": e.to_id,
             "kind": e.kind.value, "rationale_code": e.rationale_code}
            for e in sorted(graph.edges, key=lambda x: x.edge_id)
        ],
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def find_conflict_candidates(graph: EvidenceGraph) -> tuple[ConflictCandidate, ...]:
    """Find only opposing declared polarities with exactly matching context."""
    validate_graph(graph)
    evidence = [node for node in graph.nodes if node.kind == NodeKind.EVIDENCE
                and node.evidence_kind != EvidenceKind.SYNTHETIC
                and node.polarity in {EvidencePolarity.SUPPORTS, EvidencePolarity.REFUTES}]
    buckets: dict[tuple, dict[str, list[str]]] = {}
    for node in evidence:
        context = (
            normalize_claim_key(node.claim_key), node.population, node.geography, node.period,
            node.outcome, node.measure + "|" + (node.unit or ""),
        )
        bucket = buckets.setdefault(context, {"supports": [], "refutes": []})
        bucket[node.polarity.value].append(node.node_id)
    candidates = []
    for context, sides in buckets.items():
        if sides["supports"] and sides["refutes"]:
            candidates.append(ConflictCandidate(
                claim_key=context[0],
                supporting_evidence_ids=tuple(sorted(sides["supports"])),
                refuting_evidence_ids=tuple(sorted(sides["refutes"])),
                context=context[1:],
            ))
    return tuple(sorted(candidates, key=lambda item: (
        item.claim_key, item.context, item.supporting_evidence_ids, item.refuting_evidence_ids
    )))

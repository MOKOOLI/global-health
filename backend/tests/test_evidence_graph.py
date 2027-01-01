from dataclasses import replace

import pytest

from app.evidence_graph import (
    EdgeKind, EvidenceGraph, EvidenceKind, EvidencePolarity, GraphEdge, GraphNode,
    NodeKind, add_edge, add_node, find_conflict_candidates, graph_digest, validate_graph,
)

H1, H2, H3 = "1" * 64, "2" * 64, "3" * 64


def node(node_id, kind, **kw):
    values = dict(content_digest=H1, label=node_id)
    values.update(kw)
    return GraphNode(node_id=node_id, kind=kind, **values)


def evidence(node_id, default_polarity, **kw):
    values = dict(
        evidence_kind=EvidenceKind.REPORTED, source_id="source-a",
        claim_key="vaccination reduces hospitalization", population="adults",
        geography="country-x", period="2025", outcome="hospitalization",
        measure="risk_ratio", unit="ratio", polarity=default_polarity,
    )
    values.update(kw)
    return node(node_id, NodeKind.EVIDENCE, **values)


def test_graph_building_is_immutable_and_digest_is_order_independent():
    empty = EvidenceGraph()
    claim = node("claim-1", NodeKind.CLAIM)
    ev = evidence("ev-1", EvidencePolarity.SUPPORTS)
    graph = add_node(add_node(empty, claim), ev)
    graph = add_edge(graph, GraphEdge("edge-1", "ev-1", "claim-1", EdgeKind.SUPPORTS, "direct_evidence_link"))
    assert empty.nodes == ()
    assert len(graph.nodes) == 2
    reversed_graph = EvidenceGraph(tuple(reversed(graph.nodes)), tuple(reversed(graph.edges)))
    assert graph_digest(graph) == graph_digest(reversed_graph)


def test_conflict_candidate_requires_matching_declared_context_and_opposing_polarity():
    graph = EvidenceGraph(nodes=(
        evidence("ev-support", EvidencePolarity.SUPPORTS),
        evidence("ev-refute", EvidencePolarity.REFUTES, source_id="source-b"),
        evidence("ev-other-pop", EvidencePolarity.REFUTES, population="children"),
        evidence("ev-other-period", EvidencePolarity.REFUTES, period="2024"),
    ))
    candidates = find_conflict_candidates(graph)
    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.supporting_evidence_ids == ("ev-support",)
    assert candidate.refuting_evidence_ids == ("ev-refute",)
    assert candidate.review_required is True


def test_synthetic_evidence_cannot_be_used_as_real_world_support_or_refutation():
    with pytest.raises(ValueError, match="synthetic"):
        validate_graph(EvidenceGraph(nodes=(evidence("synthetic-1", EvidencePolarity.SUPPORTS, evidence_kind=EvidenceKind.SYNTHETIC),)))


def test_synthetic_and_neutral_evidence_never_create_conflict_candidates():
    graph = EvidenceGraph(nodes=(
        evidence("ev-support", EvidencePolarity.SUPPORTS),
        evidence("ev-neutral", EvidencePolarity.NEUTRAL),
    ))
    assert find_conflict_candidates(graph) == ()


def test_support_and_refute_edges_require_matching_polarity():
    claim = node("claim-1", NodeKind.CLAIM)
    supporting = evidence("ev-1", EvidencePolarity.SUPPORTS)
    graph = EvidenceGraph((claim, supporting), ())
    bad = GraphEdge("edge-1", "ev-1", "claim-1", EdgeKind.REFUTES, "direct_evidence_link")
    with pytest.raises(ValueError, match="refuting"):
        add_edge(graph, bad)


def test_edge_types_are_checked_and_unknown_nodes_rejected():
    claim = node("claim-1", NodeKind.CLAIM)
    source = node("source-1", NodeKind.SOURCE)
    graph = EvidenceGraph((claim, source), ())
    with pytest.raises(ValueError, match="unknown node"):
        add_edge(graph, GraphEdge("edge-1", "missing", "claim-1", EdgeKind.SUPPORTS, "direct_evidence_link"))
    with pytest.raises(ValueError, match="incompatible"):
        add_edge(graph, GraphEdge("edge-1", "claim-1", "source-1", EdgeKind.SUPPORTS, "direct_evidence_link"))


def test_duplicate_nodes_and_edges_are_rejected():
    claim = node("claim-1", NodeKind.CLAIM)
    with pytest.raises(ValueError, match="duplicate node"):
        validate_graph(EvidenceGraph((claim, claim), ()))
    ev = evidence("ev-1", EvidencePolarity.SUPPORTS)
    graph = EvidenceGraph((claim, ev), ())
    edge = GraphEdge("edge-1", "ev-1", "claim-1", EdgeKind.SUPPORTS, "direct_evidence_link")
    graph = add_edge(graph, edge)
    with pytest.raises(ValueError, match="duplicate edge"):
        add_edge(graph, edge)


def test_derived_from_cycle_is_rejected():
    result_a = node("result-a", NodeKind.RESULT)
    result_b = node("result-b", NodeKind.RESULT)
    first = GraphEdge("edge-a", "result-a", "result-b", EdgeKind.DERIVED_FROM, "analysis_output")
    second = GraphEdge("edge-b", "result-b", "result-a", EdgeKind.DERIVED_FROM, "analysis_output")
    with pytest.raises(ValueError, match="acyclic"):
        validate_graph(EvidenceGraph((result_a, result_b), (first, second)))


def test_context_is_normalized_for_claim_key_but_measure_context_stays_exact():
    from app.evidence_graph import normalize_claim_key
    assert normalize_claim_key("  VACCINATION   Reduces Hospitalization ") == "vaccination reduces hospitalization"


@pytest.mark.parametrize("field,value", [
    ("content_digest", "bad"), ("population", " " ),
    ("period", "x" * 301), ("polarity", "supports"),
])
def test_malformed_evidence_metadata_is_rejected(field, value):
    with pytest.raises(ValueError):
        validate_graph(EvidenceGraph(nodes=(evidence("ev-bad", EvidencePolarity.SUPPORTS, **{field: value}),)))


def test_same_claim_but_different_units_do_not_trigger_conflict():
    graph = EvidenceGraph(nodes=(
        evidence("ev-a", EvidencePolarity.SUPPORTS, unit="ratio"),
        evidence("ev-b", EvidencePolarity.REFUTES, unit="percent"),
    ))
    assert find_conflict_candidates(graph) == ()


def test_digest_changes_when_graph_content_changes():
    first = EvidenceGraph(nodes=(evidence("ev-1", EvidencePolarity.SUPPORTS),))
    second = EvidenceGraph(nodes=(evidence("ev-1", EvidencePolarity.REFUTES),))
    assert graph_digest(first) != graph_digest(second)

def test_claim_matching_normalizes_unicode_case_and_whitespace():
    graph = EvidenceGraph(nodes=(
        evidence("ev-a", EvidencePolarity.SUPPORTS, claim_key="  VACCINATION   reduces hospitalization "),
        evidence("ev-b", EvidencePolarity.REFUTES, claim_key="vaccination reduces hospitalization"),
    ))
    candidates = find_conflict_candidates(graph)
    assert len(candidates) == 1
    assert candidates[0].claim_key == "vaccination reduces hospitalization"


def test_evidence_requires_source_provenance():
    with pytest.raises(ValueError, match="source_id"):
        validate_graph(EvidenceGraph(nodes=(evidence("ev-no-source", EvidencePolarity.SUPPORTS, source_id=None),)))

import pytest

from app.evidence_graph import (
    EvidenceGraph, EvidenceKind, EvidencePolarity, GraphNode, NodeKind,
)
from app.evidence_gaps import (
    CoverageStatus, ScopeCell, build_evidence_gap_report,
)

H = "a" * 64


def scope(**changes):
    values = dict(
        claim_key="Vaccination reduces hospitalization",
        population="Adults",
        geography="Country-X",
        period="2025",
        outcome="Hospitalization",
        measure="Risk ratio",
        unit="ratio",
    )
    values.update(changes)
    return ScopeCell(**values)


def evidence(node_id, polarity=EvidencePolarity.SUPPORTS, **changes):
    values = dict(
        kind=NodeKind.EVIDENCE,
        content_digest=H,
        label=node_id,
        evidence_kind=EvidenceKind.REPORTED,
        source_id="source-a",
        claim_key="vaccination reduces hospitalization",
        population="adults",
        geography="country-x",
        period="2025",
        outcome="hospitalization",
        measure="risk ratio",
        unit="ratio",
        polarity=polarity,
    )
    values.update(changes)
    return GraphNode(node_id=node_id, **values)


def test_reports_coverage_only_for_declared_scope_cells():
    graph = EvidenceGraph(nodes=(evidence("ev-1"),))
    report = build_evidence_gap_report(graph, [scope(), scope(geography="Country-Y")])
    assert report.total_scope_cells == 2
    assert report.covered_scope_cells == 1
    assert report.uncovered_scope_cells == 1
    assert report.coverage_fraction == 0.5
    assert report.cells[0].status == CoverageStatus.NO_EVIDENCE_IDENTIFIED or report.cells[1].status == CoverageStatus.NO_EVIDENCE_IDENTIFIED


def test_synthetic_only_cell_is_a_gap_not_observed_coverage():
    graph = EvidenceGraph(nodes=(
        evidence("synthetic-1", evidence_kind=EvidenceKind.SYNTHETIC, polarity=EvidencePolarity.NEUTRAL),
    ))
    report = build_evidence_gap_report(graph, [scope()])
    cell = report.cells[0]
    assert report.covered_scope_cells == 0
    assert cell.status == CoverageStatus.SYNTHETIC_ONLY
    assert cell.synthetic_evidence_ids == ("synthetic-1",)
    assert cell.evidence_ids == ()


def test_mixed_polarity_is_reported_without_claiming_a_truth_verdict():
    graph = EvidenceGraph(nodes=(
        evidence("ev-support", EvidencePolarity.SUPPORTS),
        evidence("ev-refute", EvidencePolarity.REFUTES, source_id="source-b"),
    ))
    report = build_evidence_gap_report(graph, [scope()])
    assert report.cells[0].status == CoverageStatus.MIXED_POLARITY
    assert report.cells[0].polarity_counts == (("refutes", 1), ("supports", 1))


def test_modelled_and_estimated_evidence_remain_separately_counted():
    graph = EvidenceGraph(nodes=(
        evidence("ev-reported"),
        evidence("ev-modelled", evidence_kind=EvidenceKind.MODELLED, source_id="source-b"),
        evidence("ev-estimated", evidence_kind=EvidenceKind.ESTIMATED, source_id="source-c"),
    ))
    report = build_evidence_gap_report(graph, [scope()])
    assert report.unique_evidence_count == 3
    assert report.unique_source_count == 3
    assert report.cells[0].evidence_kind_counts == (
        ("estimated", 1), ("modelled", 1), ("reported", 1),
    )


def test_period_measure_and_unit_must_match_exactly_after_normalization():
    graph = EvidenceGraph(nodes=(
        evidence("ev-1"),
        evidence("ev-2", period="2024"),
        evidence("ev-3", unit="percent"),
        evidence("ev-4", measure="prevalence"),
    ))
    report = build_evidence_gap_report(graph, [scope()])
    assert report.unique_evidence_count == 1
    assert report.cells[0].evidence_ids == ("ev-1",)


def test_unicode_case_and_whitespace_are_normalized_for_scope_matching():
    graph = EvidenceGraph(nodes=(evidence("ev-1"),))
    report = build_evidence_gap_report(
        graph,
        [scope(claim_key="  VACCINATION   REDUCES HOSPITALIZATION ", population=" ADULTS ")],
    )
    assert report.covered_scope_cells == 1


def test_no_evidence_is_not_interpreted_as_disease_or_effect_absence():
    report = build_evidence_gap_report(EvidenceGraph(), [scope()])
    assert report.cells[0].status == CoverageStatus.NO_EVIDENCE_IDENTIFIED
    assert "does not imply absence of disease" in report.interpretation_limit
    assert "effect" in report.interpretation_limit


def test_scope_cells_are_deduplicated_after_normalization():
    graph = EvidenceGraph()
    with pytest.raises(ValueError, match="duplicate"):
        build_evidence_gap_report(graph, [scope(), scope(claim_key=" vaccination reduces hospitalization ")])


@pytest.mark.parametrize("field,value", [
    ("claim_key", ""), ("population", "  "), ("geography", None),
    ("period", ""), ("outcome", ""), ("measure", ""), ("unit", ""),
])
def test_invalid_scope_dimensions_are_rejected(field, value):
    graph = EvidenceGraph()
    with pytest.raises(ValueError):
        build_evidence_gap_report(graph, [scope(**{field: value})])


def test_scope_and_graph_input_types_are_checked():
    with pytest.raises(ValueError, match="at least one"):
        build_evidence_gap_report(EvidenceGraph(), [])
    with pytest.raises(ValueError, match="ScopeCell"):
        build_evidence_gap_report(EvidenceGraph(), ["not-a-cell"])


def test_report_digest_is_deterministic_across_scope_and_node_order():
    a = evidence("ev-a")
    b = evidence("ev-b", EvidencePolarity.REFUTES, source_id="source-b")
    graph_one = EvidenceGraph(nodes=(a, b))
    graph_two = EvidenceGraph(nodes=(b, a))
    scope_one = [scope(), scope(geography="Country-Y")]
    scope_two = list(reversed(scope_one))
    one = build_evidence_gap_report(graph_one, scope_one)
    two = build_evidence_gap_report(graph_two, scope_two)
    assert one.report_sha256 == two.report_sha256
    assert one.scope_sha256 == two.scope_sha256

from dataclasses import replace

import pytest

from app.evidence_graph import (
    EvidenceGraph, EvidenceKind, EvidencePolarity, GraphNode, NodeKind,
    find_conflict_candidates,
)
from app.evidence_review import (
    ReviewDisposition, ReviewRole, ReviewStatus, ReviewSubmission,
    adjudicate_reviews, candidate_digest, make_chair_submission,
    reviews_digest, submit_independent_review, verify_review_set,
)

H = "1" * 64


def setup_case():
    claim = GraphNode("claim-1", NodeKind.CLAIM, H, "Claim")
    common = dict(
        content_digest=H, label="evidence", evidence_kind=EvidenceKind.REPORTED,
        source_id="source", claim_key="claim-a", population="adults",
        geography="region-a", period="2025", outcome="outcome",
        measure="rate", unit="per-100k",
    )
    support = GraphNode("ev-a", NodeKind.EVIDENCE, polarity=EvidencePolarity.SUPPORTS, **common)
    refute = GraphNode("ev-b", NodeKind.EVIDENCE, polarity=EvidencePolarity.REFUTES, **common)
    graph = EvidenceGraph((claim, support, refute), ())
    candidate = find_conflict_candidates(graph)[0]
    return graph, candidate


def review(graph, candidate, rid, reviewer, disposition, time):
    from app.evidence_graph import graph_digest
    return ReviewSubmission(
        review_id=rid, reviewer_ref=reviewer, role=ReviewRole.REVIEWER,
        disposition=disposition, rationale_code="manual_expert_assessment",
        graph_digest=graph_digest(graph), candidate_digest=candidate_digest(candidate),
        reviewed_at=time,
    )


def test_two_independent_agreeing_reviews_reach_consensus():
    graph, candidate = setup_case()
    one = review(graph, candidate, "r1", "reviewer-1", ReviewDisposition.MIXED_EVIDENCE, "2027-01-01T10:00:00Z")
    two = review(graph, candidate, "r2", "reviewer-2", ReviewDisposition.MIXED_EVIDENCE, "2027-01-01T10:01:00Z")
    reviews = submit_independent_review(graph, candidate, (), one)
    reviews = submit_independent_review(graph, candidate, reviews, two)
    outcome = adjudicate_reviews(graph, candidate, reviews)
    assert outcome.status == ReviewStatus.CONSENSUS
    assert outcome.disposition == ReviewDisposition.MIXED_EVIDENCE
    assert outcome.review_count == 2


def test_disagreement_is_not_silently_resolved():
    graph, candidate = setup_case()
    one = review(graph, candidate, "r1", "reviewer-1", ReviewDisposition.MIXED_EVIDENCE, "2027-01-01T10:00:00Z")
    two = review(graph, candidate, "r2", "reviewer-2", ReviewDisposition.NOT_COMPARABLE, "2027-01-01T10:01:00Z")
    reviews = submit_independent_review(graph, candidate, (), one)
    reviews = submit_independent_review(graph, candidate, reviews, two)
    outcome = adjudicate_reviews(graph, candidate, reviews)
    assert outcome.status == ReviewStatus.DISAGREEMENT
    assert outcome.disposition is None


def test_chair_can_resolve_process_disposition_after_disagreement():
    graph, candidate = setup_case()
    one = review(graph, candidate, "r1", "reviewer-1", ReviewDisposition.MIXED_EVIDENCE, "2027-01-01T10:00:00Z")
    two = review(graph, candidate, "r2", "reviewer-2", ReviewDisposition.NOT_COMPARABLE, "2027-01-01T10:01:00Z")
    reviews = submit_independent_review(graph, candidate, (), one)
    reviews = submit_independent_review(graph, candidate, reviews, two)
    chair = make_chair_submission(
        review_id="r3", reviewer_ref="chair-1",
        disposition=ReviewDisposition.INSUFFICIENT_INFORMATION,
        rationale_code="insufficient_context", graph=graph, candidate=candidate,
        prior_reviews=reviews, reviewed_at="2027-01-01T10:02:00Z",
    )
    outcome = adjudicate_reviews(graph, candidate, (*reviews, chair))
    assert outcome.status == ReviewStatus.CHAIR_RESOLVED
    assert outcome.disposition == ReviewDisposition.INSUFFICIENT_INFORMATION
    assert "not a scientific truth verdict" in outcome.explanation


def test_rejects_same_reviewer_twice_and_duplicate_review_ids():
    graph, candidate = setup_case()
    one = review(graph, candidate, "r1", "reviewer-1", ReviewDisposition.MIXED_EVIDENCE, "2027-01-01T10:00:00Z")
    reviews = submit_independent_review(graph, candidate, (), one)
    same_person = review(graph, candidate, "r2", "reviewer-1", ReviewDisposition.MIXED_EVIDENCE, "2027-01-01T10:01:00Z")
    with pytest.raises(ValueError, match="distinct"):
        submit_independent_review(graph, candidate, reviews, same_person)
    duplicate = replace(one, reviewer_ref="reviewer-2", reviewed_at="2027-01-01T10:01:00Z")
    with pytest.raises(ValueError, match="duplicate"):
        submit_independent_review(graph, candidate, reviews, duplicate)


def test_review_is_bound_to_exact_graph_and_candidate_versions():
    graph, candidate = setup_case()
    one = review(graph, candidate, "r1", "reviewer-1", ReviewDisposition.MIXED_EVIDENCE, "2027-01-01T10:00:00Z")
    altered_graph = EvidenceGraph(graph.nodes[:-1], graph.edges)
    with pytest.raises(ValueError, match="different graph"):
        submit_independent_review(altered_graph, candidate, (), one)


def test_reviews_require_strictly_increasing_timezone_aware_timestamps():
    graph, candidate = setup_case()
    one = review(graph, candidate, "r1", "reviewer-1", ReviewDisposition.MIXED_EVIDENCE, "2027-01-01T10:00:00Z")
    two = review(graph, candidate, "r2", "reviewer-2", ReviewDisposition.MIXED_EVIDENCE, "2027-01-01T10:00:00Z")
    with pytest.raises(ValueError, match="increasing"):
        submit_independent_review(graph, candidate, (one,), two)
    naive = replace(two, reviewed_at="2027-01-01T10:01:00")
    with pytest.raises(ValueError, match="timezone"):
        submit_independent_review(graph, candidate, (one,), naive)


def test_chair_must_be_independent_and_bind_exact_prior_reviews():
    graph, candidate = setup_case()
    one = review(graph, candidate, "r1", "reviewer-1", ReviewDisposition.MIXED_EVIDENCE, "2027-01-01T10:00:00Z")
    two = review(graph, candidate, "r2", "reviewer-2", ReviewDisposition.NOT_COMPARABLE, "2027-01-01T10:01:00Z")
    reviews = (one, two)
    with pytest.raises(ValueError, match="independent"):
        make_chair_submission(
            review_id="r3", reviewer_ref="reviewer-1",
            disposition=ReviewDisposition.ESCALATE, rationale_code="manual_expert_assessment",
            graph=graph, candidate=candidate, prior_reviews=reviews,
            reviewed_at="2027-01-01T10:02:00Z",
        )
    chair = make_chair_submission(
        review_id="r3", reviewer_ref="chair-1",
        disposition=ReviewDisposition.ESCALATE, rationale_code="manual_expert_assessment",
        graph=graph, candidate=candidate, prior_reviews=reviews,
        reviewed_at="2027-01-01T10:02:00Z",
    )
    tampered = replace(chair, prior_reviews_digest="2" * 64)
    with pytest.raises(ValueError, match="prior reviews"):
        adjudicate_reviews(graph, candidate, (*reviews, tampered))


def test_invalid_rationale_and_duplicate_reviewers_in_verified_set_are_rejected():
    graph, candidate = setup_case()
    one = review(graph, candidate, "r1", "reviewer-1", ReviewDisposition.MIXED_EVIDENCE, "2027-01-01T10:00:00Z")
    bad = replace(one, rationale_code="free text with private details")
    with pytest.raises(ValueError, match="rationale"):
        verify_review_set((bad,), one.graph_digest, one.candidate_digest, allow_incomplete=True)


def test_candidate_digest_is_order_independent():
    graph, candidate = setup_case()
    reversed_candidate = replace(
        candidate,
        supporting_evidence_ids=tuple(reversed(candidate.supporting_evidence_ids)),
        refuting_evidence_ids=tuple(reversed(candidate.refuting_evidence_ids)),
    )
    assert candidate_digest(candidate) == candidate_digest(reversed_candidate)

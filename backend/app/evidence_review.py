"""Version-bound, human-led adjudication of evidence conflict candidates."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import hashlib
import json
import re
from typing import Iterable

from .evidence_graph import ConflictCandidate, EvidenceGraph, graph_digest


class ReviewDisposition(str, Enum):
    CONSISTENT_SUPPORT = "consistent_support"
    CONSISTENT_REFUTATION = "consistent_refutation"
    MIXED_EVIDENCE = "mixed_evidence"
    NOT_COMPARABLE = "not_comparable"
    INSUFFICIENT_INFORMATION = "insufficient_information"
    DATA_QUALITY_CONCERN = "data_quality_concern"
    ESCALATE = "escalate"


class ReviewRole(str, Enum):
    REVIEWER = "reviewer"
    CHAIR = "chair"


class ReviewStatus(str, Enum):
    NEEDS_REVIEW = "needs_review"
    CONSENSUS = "consensus"
    DISAGREEMENT = "disagreement"
    CHAIR_RESOLVED = "chair_resolved"
    STALE = "stale"


@dataclass(frozen=True, slots=True)
class ReviewSubmission:
    review_id: str
    reviewer_ref: str
    role: ReviewRole
    disposition: ReviewDisposition
    rationale_code: str
    graph_digest: str
    candidate_digest: str
    reviewed_at: str
    prior_reviews_digest: str | None = None


@dataclass(frozen=True, slots=True)
class ReviewOutcome:
    status: ReviewStatus
    disposition: ReviewDisposition | None
    review_count: int
    reviewer_refs: tuple[str, ...]
    graph_digest: str
    candidate_digest: str
    explanation: str
    outcome_digest: str


_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_SHA = re.compile(r"^[0-9a-f]{64}$")
_RATIONALES = frozenset({
    "independent_methods", "population_difference", "time_period_difference",
    "outcome_definition_difference", "measurement_difference",
    "study_limitations", "source_quality_issue", "insufficient_context",
    "evidence_agreement", "evidence_disagreement", "manual_expert_assessment",
})


def _parse_time(value: str) -> datetime:
    if not isinstance(value, str) or len(value) > 40:
        raise ValueError("reviewed_at must be timezone-aware ISO-8601")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("reviewed_at must be timezone-aware ISO-8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("reviewed_at must include timezone")
    return parsed


def candidate_digest(candidate: ConflictCandidate) -> str:
    if not isinstance(candidate, ConflictCandidate) or candidate.review_required is not True:
        raise ValueError("candidate must be a review-required ConflictCandidate")
    if not candidate.supporting_evidence_ids or not candidate.refuting_evidence_ids:
        raise ValueError("candidate must contain both evidence directions")
    if len(candidate.context) != 5 or any(not isinstance(v, str) or not v for v in candidate.context):
        raise ValueError("candidate context must contain five non-empty dimensions")
    payload = {
        "claim_key": candidate.claim_key,
        "supporting": sorted(candidate.supporting_evidence_ids),
        "refuting": sorted(candidate.refuting_evidence_ids),
        "context": list(candidate.context),
        "review_required": candidate.review_required,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _submission_payload(s: ReviewSubmission) -> dict:
    return {
        "review_id": s.review_id, "reviewer_ref": s.reviewer_ref,
        "role": s.role.value, "disposition": s.disposition.value,
        "rationale_code": s.rationale_code, "graph_digest": s.graph_digest,
        "candidate_digest": s.candidate_digest, "reviewed_at": s.reviewed_at,
        "prior_reviews_digest": s.prior_reviews_digest,
    }


def reviews_digest(reviews: Iterable[ReviewSubmission]) -> str:
    items = tuple(reviews)
    payload = [_submission_payload(s) for s in items]
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _validate_review(review: ReviewSubmission, expected_graph: str, expected_candidate: str) -> None:
    if not isinstance(review, ReviewSubmission):
        raise ValueError("invalid review submission")
    if not _ID.fullmatch(review.review_id) or not _ID.fullmatch(review.reviewer_ref):
        raise ValueError("invalid review or reviewer reference")
    if not isinstance(review.role, ReviewRole) or not isinstance(review.disposition, ReviewDisposition):
        raise ValueError("invalid review role or disposition")
    if review.rationale_code not in _RATIONALES:
        raise ValueError("unapproved rationale code")
    if review.graph_digest != expected_graph or review.candidate_digest != expected_candidate:
        raise ValueError("review is bound to a different graph or candidate version")
    if review.prior_reviews_digest is not None and not _SHA.fullmatch(review.prior_reviews_digest):
        raise ValueError("invalid prior_reviews_digest")
    _parse_time(review.reviewed_at)


def submit_independent_review(
    graph: EvidenceGraph,
    candidate: ConflictCandidate,
    existing: Iterable[ReviewSubmission],
    submission: ReviewSubmission,
) -> tuple[ReviewSubmission, ...]:
    """Append review after checking graph/candidate version and independence."""
    current_graph = graph_digest(graph)
    current_candidate = candidate_digest(candidate)
    prior = tuple(existing)
    verify_review_set(prior, current_graph, current_candidate, allow_incomplete=True)
    _validate_review(submission, current_graph, current_candidate)
    if submission.role != ReviewRole.REVIEWER:
        raise ValueError("independent submissions must use reviewer role")
    if any(item.role == ReviewRole.CHAIR for item in prior):
        raise ValueError("independent review is closed after chair review")
    if any(item.review_id == submission.review_id for item in prior):
        raise ValueError("duplicate review_id")
    if any(item.reviewer_ref == submission.reviewer_ref for item in prior):
        raise ValueError("independent reviewers must be distinct")
    if prior and _parse_time(submission.reviewed_at) <= _parse_time(prior[-1].reviewed_at):
        raise ValueError("review timestamps must be strictly increasing")
    if submission.prior_reviews_digest is not None:
        raise ValueError("independent review cannot reference prior review contents")
    return (*prior, submission)


def verify_review_set(
    reviews: Iterable[ReviewSubmission],
    expected_graph_digest: str,
    expected_candidate_digest: str,
    *,
    allow_incomplete: bool = False,
) -> tuple[ReviewSubmission, ...]:
    if not _SHA.fullmatch(expected_graph_digest) or not _SHA.fullmatch(expected_candidate_digest):
        raise ValueError("expected graph and candidate digests must be SHA-256")
    items = tuple(reviews)
    seen_ids: set[str] = set()
    seen_reviewers: set[str] = set()
    last_time: datetime | None = None
    chair_seen = False
    for review in items:
        _validate_review(review, expected_graph_digest, expected_candidate_digest)
        if review.review_id in seen_ids or review.reviewer_ref in seen_reviewers:
            raise ValueError("duplicate review or reviewer")
        seen_ids.add(review.review_id)
        seen_reviewers.add(review.reviewer_ref)
        when = _parse_time(review.reviewed_at)
        if last_time is not None and when <= last_time:
            raise ValueError("review timestamps must be strictly increasing")
        last_time = when
        if review.role == ReviewRole.CHAIR:
            if chair_seen or review is not items[-1]:
                raise ValueError("chair review must be unique and last")
            chair_seen = True
            if len(items) < 3:
                raise ValueError("chair review requires two independent reviews")
            if review.prior_reviews_digest != reviews_digest(items[:-1]):
                raise ValueError("chair review must bind the exact prior reviews")
        elif review.prior_reviews_digest is not None:
            raise ValueError("reviewer submission cannot bind prior review digest")
    if not allow_incomplete and len(items) < 2:
        raise ValueError("at least two independent reviews are required")
    if chair_seen and items[-1].reviewer_ref in {x.reviewer_ref for x in items[:-1]}:
        raise ValueError("chair must be independent from reviewers")
    return items


def adjudicate_reviews(
    graph: EvidenceGraph,
    candidate: ConflictCandidate,
    reviews: Iterable[ReviewSubmission],
) -> ReviewOutcome:
    """Return consensus/disagreement; chair resolves process disposition only."""
    graph_hash = graph_digest(graph)
    candidate_hash = candidate_digest(candidate)
    items = verify_review_set(reviews, graph_hash, candidate_hash)
    reviewers = tuple(item.reviewer_ref for item in items)
    chair = items[-1] if items[-1].role == ReviewRole.CHAIR else None
    independent = items[:-1] if chair else items
    first_two = independent[:2]
    if len(independent) < 2:
        raise ValueError("two independent reviews are required")
    if chair:
        status = ReviewStatus.CHAIR_RESOLVED
        disposition = chair.disposition
        explanation = "Chair resolved the review-process disposition; this is not a scientific truth verdict."
    elif first_two[0].disposition == first_two[1].disposition:
        status = ReviewStatus.CONSENSUS
        disposition = first_two[0].disposition
        explanation = "Two independent reviewers agreed on the review disposition."
    else:
        status = ReviewStatus.DISAGREEMENT
        disposition = None
        explanation = "Independent reviewers disagreed; chair review is required."
    payload = {
        "status": status.value, "disposition": disposition.value if disposition else None,
        "review_count": len(items), "reviewers": list(reviewers),
        "graph_digest": graph_hash, "candidate_digest": candidate_hash,
        "reviews_digest": reviews_digest(items),
    }
    outcome_hash = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return ReviewOutcome(
        status=status, disposition=disposition, review_count=len(items),
        reviewer_refs=reviewers, graph_digest=graph_hash,
        candidate_digest=candidate_hash, explanation=explanation,
        outcome_digest=outcome_hash,
    )


def make_chair_submission(
    *,
    review_id: str,
    reviewer_ref: str,
    disposition: ReviewDisposition,
    rationale_code: str,
    graph: EvidenceGraph,
    candidate: ConflictCandidate,
    prior_reviews: Iterable[ReviewSubmission],
    reviewed_at: str,
) -> ReviewSubmission:
    prior = tuple(prior_reviews)
    graph_hash = graph_digest(graph)
    candidate_hash = candidate_digest(candidate)
    verify_review_set(prior, graph_hash, candidate_hash)
    if len(prior) != 2 or any(x.role != ReviewRole.REVIEWER for x in prior):
        raise ValueError("chair requires exactly two independent reviewer submissions")
    if reviewer_ref in {x.reviewer_ref for x in prior}:
        raise ValueError("chair must be independent from reviewers")
    if _parse_time(reviewed_at) <= _parse_time(prior[-1].reviewed_at):
        raise ValueError("chair timestamp must follow both reviews")
    return ReviewSubmission(
        review_id=review_id, reviewer_ref=reviewer_ref, role=ReviewRole.CHAIR,
        disposition=disposition, rationale_code=rationale_code,
        graph_digest=graph_hash, candidate_digest=candidate_hash,
        reviewed_at=reviewed_at, prior_reviews_digest=reviews_digest(prior),
    )

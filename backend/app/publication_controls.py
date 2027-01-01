"""Controlled corrections, withdrawals and reproducible export contracts."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import hashlib, json, re
from typing import Iterable

_SHA = re.compile(r"^[0-9a-f]{64}$")
_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
_LICENSES = {"verified", "unverified", "restricted", "unknown"}

class ReportState(str, Enum):
    DRAFT="draft"; PUBLISHED="published"; CORRECTED="corrected"; WITHDRAWN="withdrawn"; SUPERSEDED="superseded"
class CorrectionSeverity(str, Enum):
    MINOR="minor"; MATERIAL="material"
class PublicationAction(str, Enum):
    PUBLISH="publish"; CORRECT="correct"; WITHDRAW="withdraw"; SUPERSEDE="supersede"

@dataclass(frozen=True, slots=True)
class ReportPublication:
    publication_id:str; organization_id:str; artifact_id:str; version_number:int
    manifest_sha256:str; state:ReportState; audience:str; published_at:str
@dataclass(frozen=True, slots=True)
class CorrectionRecord:
    correction_id:str; organization_id:str; publication_id:str
    prior_manifest_sha256:str; replacement_manifest_sha256:str
    reason_code:str; severity:CorrectionSeverity; summary:str; created_by:str; created_at:str
@dataclass(frozen=True, slots=True)
class WithdrawalRecord:
    withdrawal_id:str; organization_id:str; publication_id:str
    prior_manifest_sha256:str; reason_code:str; public_notice:str; created_by:str; created_at:str
@dataclass(frozen=True, slots=True)
class PublicationEvent:
    event_id:str; organization_id:str; publication_id:str; action:PublicationAction
    from_state:ReportState; to_state:ReportState; reason_code:str; actor_id:str
    occurred_at:str; previous_event_sha256:str|None; event_sha256:str
@dataclass(frozen=True, slots=True)
class NotificationIntent:
    notification_id:str; organization_id:str; publication_id:str; event_id:str
    template_code:str; recipient_group:str; created_at:str
@dataclass(frozen=True, slots=True)
class ExportManifest:
    export_id:str; organization_id:str; publication_id:str; publication_manifest_sha256:str
    format:str; created_at:str; content_sha256:str; content_size_bytes:int
    license_statuses:tuple[str,...]; manifest_sha256:str

def _token(v, name):
    if not isinstance(v,str) or not _TOKEN.fullmatch(v): raise ValueError(f"invalid {name}")
def _digest(v,name):
    if not isinstance(v,str) or not _SHA.fullmatch(v): raise ValueError(f"{name} must be lowercase SHA-256")
def _time(v,name):
    if not isinstance(v,str) or len(v)>40: raise ValueError(f"invalid {name}")
    try: d=datetime.fromisoformat(v.replace("Z","+00:00"))
    except ValueError as e: raise ValueError(f"{name} must be ISO-8601") from e
    if d.tzinfo is None or d.utcoffset() is None: raise ValueError(f"{name} must include timezone")
    return d
def _choice(v, allowed, name):
    if not isinstance(v, str) or v not in allowed: raise ValueError(f"invalid {name}")
def _hash(p):
    return hashlib.sha256(json.dumps(p,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
def _pub(p):
    for f in ("publication_id","organization_id","artifact_id"): _token(getattr(p,f),f)
    if not isinstance(p.version_number,int) or isinstance(p.version_number,bool) or p.version_number<1: raise ValueError("version_number must be positive")
    _digest(p.manifest_sha256,"manifest_sha256")
    if not isinstance(p.state,ReportState): raise ValueError("invalid publication state")
    _choice(p.audience, {"public","internal"}, "audience")
    _time(p.published_at,"published_at")

def create_correction(p, *, correction_id, replacement_manifest_sha256, reason_code, severity, summary, created_by, created_at):
    _pub(p)
    if p.state not in {ReportState.PUBLISHED,ReportState.CORRECTED}: raise ValueError("only an active publication can be corrected")
    _token(correction_id,"correction_id"); _digest(replacement_manifest_sha256,"replacement_manifest_sha256")
    if replacement_manifest_sha256==p.manifest_sha256: raise ValueError("correction must reference a different immutable manifest")
    _choice(reason_code, {"source_correction","data_quality_issue","methodology_error","interpretation_change","licensing_change","privacy_or_safety","editorial_clarification"}, "correction reason code")
    if not isinstance(severity,CorrectionSeverity): raise ValueError("invalid correction severity")
    if not isinstance(summary,str) or not summary.strip() or len(summary)>2000: raise ValueError("correction summary is required and must be <= 2000 characters")
    _token(created_by,"created_by"); t=_time(created_at,"created_at")
    if t<_time(p.published_at,"published_at"): raise ValueError("correction cannot predate publication")
    return CorrectionRecord(correction_id,p.organization_id,p.publication_id,p.manifest_sha256,replacement_manifest_sha256,reason_code,severity,summary.strip(),created_by,t.isoformat().replace("+00:00","Z"))

def create_withdrawal(p, *, withdrawal_id, reason_code, public_notice, created_by, created_at):
    _pub(p)
    if p.state not in {ReportState.PUBLISHED,ReportState.CORRECTED}: raise ValueError("only an active publication can be withdrawn")
    _token(withdrawal_id,"withdrawal_id")
    _choice(reason_code, {"source_retracted","license_revoked","privacy_or_safety","material_error","legal_request","duplicate_publication"}, "withdrawal reason code")
    if not isinstance(public_notice,str) or not public_notice.strip() or len(public_notice)>2000: raise ValueError("a concise public withdrawal notice is required")
    _token(created_by,"created_by"); t=_time(created_at,"created_at")
    if t<_time(p.published_at,"published_at"): raise ValueError("withdrawal cannot predate publication")
    return WithdrawalRecord(withdrawal_id,p.organization_id,p.publication_id,p.manifest_sha256,reason_code,public_notice.strip(),created_by,t.isoformat().replace("+00:00","Z"))

_ALLOWED_TRANSITIONS = {
    (PublicationAction.PUBLISH, ReportState.DRAFT, ReportState.PUBLISHED),
    (PublicationAction.CORRECT, ReportState.PUBLISHED, ReportState.CORRECTED),
    (PublicationAction.CORRECT, ReportState.CORRECTED, ReportState.CORRECTED),
    (PublicationAction.WITHDRAW, ReportState.PUBLISHED, ReportState.WITHDRAWN),
    (PublicationAction.WITHDRAW, ReportState.CORRECTED, ReportState.WITHDRAWN),
    (PublicationAction.SUPERSEDE, ReportState.PUBLISHED, ReportState.SUPERSEDED),
    (PublicationAction.SUPERSEDE, ReportState.CORRECTED, ReportState.SUPERSEDED),
}

def _valid_transition(action, from_state, to_state):
    return (action, from_state, to_state) in _ALLOWED_TRANSITIONS

def create_publication_event(*, event_id, organization_id, publication_id, action, from_state, to_state, reason_code, actor_id, occurred_at, previous_event_sha256=None):
    for v,n in ((event_id,"event_id"),(organization_id,"organization_id"),(publication_id,"publication_id"),(actor_id,"actor_id"),(reason_code,"reason_code")): _token(v,n)
    if not isinstance(action,PublicationAction) or not isinstance(from_state,ReportState) or not isinstance(to_state,ReportState): raise ValueError("invalid publication event enum")
    t=_time(occurred_at,"occurred_at")
    if not _valid_transition(action, from_state, to_state): raise ValueError("invalid publication state transition")
    if previous_event_sha256 is not None: _digest(previous_event_sha256,"previous_event_sha256")
    ts=t.isoformat().replace("+00:00","Z")
    payload={"event_id":event_id,"organization_id":organization_id,"publication_id":publication_id,"action":action.value,"from_state":from_state.value,"to_state":to_state.value,"reason_code":reason_code,"actor_id":actor_id,"occurred_at":ts,"previous_event_sha256":previous_event_sha256}
    return PublicationEvent(event_id,organization_id,publication_id,action,from_state,to_state,reason_code,actor_id,ts,previous_event_sha256,_hash(payload))

def verify_publication_event_chain(events:Iterable[PublicationEvent], *, expected_head=None):
    if expected_head is not None:
        try: _digest(expected_head, "expected_head")
        except ValueError: return False
    previous=None; last=None; seen_ids=set(); organization=None; publication=None; prior_time=None; prior_state=None
    try:
        for e in events:
            if not isinstance(e, PublicationEvent): return False
            for value, name in ((e.event_id,"event_id"),(e.organization_id,"organization_id"),(e.publication_id,"publication_id"),(e.actor_id,"actor_id"),(e.reason_code,"reason_code")):
                _token(value, name)
            if e.event_id in seen_ids: return False
            seen_ids.add(e.event_id)
            if organization is None:
                organization, publication = e.organization_id, e.publication_id
                if e.from_state is not ReportState.DRAFT or e.action is not PublicationAction.PUBLISH: return False
            elif (e.organization_id, e.publication_id) != (organization, publication):
                return False
            if prior_state in {ReportState.WITHDRAWN, ReportState.SUPERSEDED}: return False
            if e.previous_event_sha256!=previous: return False
            current_time=_time(e.occurred_at, "occurred_at")
            if prior_time is not None and current_time < prior_time: return False
            if not isinstance(e.action, PublicationAction) or not isinstance(e.from_state, ReportState) or not isinstance(e.to_state, ReportState): return False
            if prior_state is not None and e.from_state is not prior_state: return False
            if not _valid_transition(e.action, e.from_state, e.to_state): return False
            p={"event_id":e.event_id,"organization_id":e.organization_id,"publication_id":e.publication_id,"action":e.action.value,"from_state":e.from_state.value,"to_state":e.to_state.value,"reason_code":e.reason_code,"actor_id":e.actor_id,"occurred_at":e.occurred_at,"previous_event_sha256":e.previous_event_sha256}
            if _hash(p)!=e.event_sha256: return False
            previous=last=e.event_sha256; prior_time=current_time; prior_state=e.to_state
    except (AttributeError, TypeError, ValueError):
        return False
    if last is None: return False
    return last==expected_head if expected_head is not None else True

def create_notification_intent(*, notification_id, organization_id, publication_id, event_id, template_code, recipient_group, created_at):
    for v,n in ((notification_id,"notification_id"),(organization_id,"organization_id"),(publication_id,"publication_id"),(event_id,"event_id"),(template_code,"template_code"),(recipient_group,"recipient_group")): _token(v,n)
    t=_time(created_at,"created_at")
    return NotificationIntent(notification_id,organization_id,publication_id,event_id,template_code,recipient_group,t.isoformat().replace("+00:00","Z"))

def create_export_manifest(*, export_id, organization_id, publication, format, created_at, content:bytes, license_statuses:Iterable[str]):
    _pub(publication); _token(export_id,"export_id"); _token(organization_id,"organization_id")
    if publication.organization_id!=organization_id: raise ValueError("export and publication organization mismatch")
    _choice(format, {"json","csv","pdf"}, "export format")
    t=_time(created_at,"created_at")
    if not isinstance(content,bytes) or not content: raise ValueError("export content must be non-empty bytes")
    if isinstance(license_statuses, (str, bytes)):
        raise ValueError("license_statuses must be an iterable of status values")
    try: raw_licenses=tuple(license_statuses)
    except TypeError as exc: raise ValueError("invalid license statuses") from exc
    if any(not isinstance(x, str) or x not in _LICENSES for x in raw_licenses):
        raise ValueError("invalid or missing license status")
    licenses=tuple(sorted(set(raw_licenses)))
    if not licenses: raise ValueError("invalid or missing license status")
    if publication.audience=="public" and any(x!="verified" for x in licenses): raise ValueError("public export blocked until every source license is verified")
    if publication.state not in {ReportState.PUBLISHED,ReportState.CORRECTED}: raise ValueError("only active publications can be exported")
    ts=t.isoformat().replace("+00:00","Z"); ch=hashlib.sha256(content).hexdigest()
    p={"export_id":export_id,"organization_id":organization_id,"publication_id":publication.publication_id,"publication_manifest_sha256":publication.manifest_sha256,"format":format,"created_at":ts,"content_sha256":ch,"content_size_bytes":len(content),"license_statuses":licenses}
    return ExportManifest(export_id,organization_id,publication.publication_id,publication.manifest_sha256,format,ts,ch,len(content),licenses,_hash(p))

def validate_export_manifest(m:ExportManifest):
    for v,n in ((m.export_id,"export_id"),(m.organization_id,"organization_id"),(m.publication_id,"publication_id")): _token(v,n)
    for v,n in ((m.publication_manifest_sha256,"publication_manifest_sha256"),(m.content_sha256,"content_sha256"),(m.manifest_sha256,"manifest_sha256")): _digest(v,n)
    t=_time(m.created_at,"created_at")
    if not isinstance(m.format,str) or m.format not in {"json","csv","pdf"} or not isinstance(m.content_size_bytes,int) or isinstance(m.content_size_bytes,bool) or m.content_size_bytes<=0: raise ValueError("invalid export format or size")
    # Validate element types before set/sort: malformed untrusted values must
    # fail closed with a domain error, never leak TypeError from comparisons.
    if not isinstance(m.license_statuses, tuple) or not m.license_statuses:
        raise ValueError("invalid export license statuses")
    if any(not isinstance(x, str) or x not in _LICENSES for x in m.license_statuses):
        raise ValueError("invalid export license statuses")
    if tuple(sorted(set(m.license_statuses))) != m.license_statuses:
        raise ValueError("invalid export license statuses")
    p={"export_id":m.export_id,"organization_id":m.organization_id,"publication_id":m.publication_id,"publication_manifest_sha256":m.publication_manifest_sha256,"format":m.format,"created_at":t.isoformat().replace("+00:00","Z"),"content_sha256":m.content_sha256,"content_size_bytes":m.content_size_bytes,"license_statuses":m.license_statuses}
    if _hash(p)!=m.manifest_sha256: raise ValueError("export manifest integrity mismatch")

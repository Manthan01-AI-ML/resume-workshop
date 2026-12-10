from difflib import SequenceMatcher
from uuid import uuid4

from fastapi import HTTPException
from google.api_core.exceptions import Aborted, AlreadyExists, FailedPrecondition
from google.cloud import firestore

from parsing import MAX_TEXT


def read(reference, transaction=None):
    snapshot = reference.get(transaction=transaction)
    if not snapshot.exists:
        raise HTTPException(404, "This resume, version or preview could not be found.")
    return snapshot.to_dict()


def resume_version(resume, version):
    return resume.collection("versions").document(str(version))


def version_evidence(resume, version, saved):
    if "evidence" in saved:
        return saved["evidence"]
    if version == 1:
        return saved["sections"]
    # Older versions recorded the origin on the proposal, without an evidence snapshot.
    evidence = read(resume_version(resume, 1))["sections"]
    applied = resume.collection("proposals").where(filter=firestore.FieldFilter("applied", "<=", version))
    for snapshot in applied.order_by("applied").stream():
        proposal = snapshot.to_dict()
        if "reason" not in proposal:
            evidence[proposal["section"]]["text"] = proposal.get("applied_after", proposal["after"])
    return evidence


def create_resume(db, filename, sections, owner, jd="", import_details=None):
    resume = db.collection("resumes").document(uuid4().hex)
    batch = db.batch()
    state = {"active": 1, "filename": filename, "job_revision": 0, "owner": owner, "jd": jd}
    if import_details is not None:
        state["import_details"] = import_details
    batch.create(resume, state)
    batch.create(resume_version(resume, 1), {"sections": sections})
    batch.commit()
    return resume.id


def job_changes(state, company, jd):
    changes = {key: value for key, value in {"company": company, "jd": jd}.items()
               if value is not None and value != state.get(key, "")}
    if changes:
        changes["job_revision"] = state.get("job_revision", 0) + 1
    return changes


@firestore.transactional
def save_turn(transaction, resume, initial, changes, turn, proposal):
    state = read(resume, transaction)
    if (state["active"] != initial["active"]
            or state.get("job_revision", 0) != initial.get("job_revision", 0)):
        raise HTTPException(409, "The resume or target job changed while you were editing. Send your message again.")
    if changes:
        transaction.update(resume, changes)
    if proposal is not None:
        transaction.create(resume.collection("proposals").document(turn["proposal"]), proposal)
    transaction.create(resume.collection("turns").document(), turn)


@firestore.transactional
def refresh_match(transaction, resume, initial, match):
    state = read(resume, transaction)
    if all(state.get(key) == initial.get(key) for key in ("active", "job_revision", "job_match")):
        transaction.update(resume, {"job_match": match})


def selectable_changes(before, after):
    old, new = before.splitlines(keepends=True), after.splitlines(keepends=True)
    if len(old) != len(new) or len(old) > 500:
        return []
    edits = SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
    if any(operation not in {"equal", "replace"} or b - a != d - c for operation, a, b, c, d in edits):
        return []
    return [(i, original, revised) for i, (original, revised) in enumerate(zip(old, new)) if original != revised]


def apply_proposal(db, resume, proposal_ref, selected=None):
    for _ in range(3):
        snapshot = resume.get()
        state = snapshot.to_dict()
        if state is None:
            raise HTTPException(404, "This resume could not be found.")
        proposal = read(proposal_ref)
        if "applied" in proposal:
            return
        current = state["active"]
        if current != proposal["base"] or state.get("job_revision", 0) != proposal.get("job_revision", 0):
            raise HTTPException(409, "The resume or target job changed. Create a fresh preview.")

        after = proposal["after"]
        if selected is not None:
            choices = {index: revised for index, _, revised in selectable_changes(proposal["before"], after)}
            if not selected or selected - choices.keys():
                raise HTTPException(422, "Choose at least one of the changes shown in the preview.")
            after = "".join(choices[i] if i in selected else line
                            for i, line in enumerate(proposal["before"].splitlines(keepends=True)))
        version = read(resume_version(resume, current))
        index = proposal["section"]
        evidence = version_evidence(resume, current, version)
        sections = [dict(section) for section in version["sections"]]
        sections[index]["text"] = after
        if sum(len(item["text"]) for item in sections) > MAX_TEXT:
            raise HTTPException(422, "The selected changes would put the resume over 30,000 characters.")
        next_version = current + 1
        update = {"active": next_version}
        if "reason" not in proposal:
            evidence[index]["text"] = after
            if state.get("job_match"):
                update["job_match"] = {**state["job_match"], "evidence_stale": True}
        batch = db.batch()
        batch.create(resume_version(resume, next_version), {"sections": sections, "evidence": evidence})
        batch.update(resume, update, option=db.write_option(last_update_time=snapshot.update_time))
        saved = {"applied": next_version}
        if after != proposal["after"]:
            saved["applied_after"] = after
        batch.update(proposal_ref, saved)
        try:
            batch.commit()
            return
        except (Aborted, AlreadyExists, FailedPrecondition):
            # Read again to distinguish an already-saved edit from a competing change.
            continue
    raise HTTPException(409, "The resume was updated at the same time. Open it and try again.")

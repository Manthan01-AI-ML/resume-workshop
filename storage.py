from uuid import uuid4

from fastapi import HTTPException
from google.cloud import firestore


def read(reference, transaction=None):
    snapshot = reference.get(transaction=transaction)
    if not snapshot.exists:
        raise HTTPException(404, "This resume, version or preview could not be found.")
    return snapshot.to_dict()


def resume_version(resume, version):
    return resume.collection("versions").document(str(version))


def create_resume(db, filename, sections, owner):
    resume = db.collection("resumes").document(uuid4().hex)
    batch = db.batch()
    batch.create(resume, {"active": 1, "filename": filename, "job_revision": 0, "owner": owner})
    batch.create(resume_version(resume, 1), {"sections": sections})
    batch.commit()
    return resume.id


@firestore.transactional
def update_job(transaction, resume, company, jd):
    state = read(resume, transaction)
    changes = {key: value for key, value in {"company": company, "jd": jd}.items()
               if value is not None and value != state.get(key, "")}
    if changes:
        changes["job_revision"] = state.get("job_revision", 0) + 1
        transaction.update(resume, changes)
        state.update(changes)
    return state


@firestore.transactional
def apply_proposal(transaction, resume, proposal_ref):
    proposal = read(proposal_ref, transaction)
    if "applied" in proposal:
        return
    state = read(resume, transaction)
    current = state["active"]
    if current != proposal["base"] or state.get("job_revision", 0) != proposal.get("job_revision", 0):
        raise HTTPException(409, "The resume or target job changed. Create a fresh preview.")
    sections = read(resume_version(resume, current), transaction)["sections"]
    sections[proposal["section"]]["text"] = proposal["after"]
    next_version = current + 1
    transaction.create(resume_version(resume, next_version), {"sections": sections})
    transaction.update(resume, {"active": next_version})
    transaction.update(proposal_ref, {"applied": next_version})

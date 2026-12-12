"""Summary and chat QA endpoints for ingested sources.

Provides:
- POST /api/v1/sources/{source_id}/summary   → generate a summary of a source
- POST /api/v1/sources/{source_id}/ask       → ask a question about a source
  using retrieval-augmented generation (RAG) over Qdrant vectors.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, require_workspace_membership
from app.db.models.source import Source
from app.db.models.user import User
from app.db.models.workspace_member import WorkspaceMember

router = APIRouter(prefix="/sources", tags=["summaries"])


def _check_workspace_membership(workspace_id: str, db: Session, current_user: User) -> None:
    """Raise 403 if current_user is not a member of workspace_id."""
    member = (
        db.query(WorkspaceMember)
        .filter_by(workspace_id=workspace_id, user_id=current_user.id)
        .first()
    )
    if not member:
        raise HTTPException(status_code=403, detail="Access denied to this workspace")


@router.post("/{source_id}/summary", status_code=status.HTTP_200_OK)
def generate_summary(
    source_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_workspace_membership),
):
    """Generate a summary of the source's content.

    Retrieves the most relevant chunks via Qdrant and returns a concise
    summary.  In a full implementation this would use an LLM (e.g. OpenAI,
    Anthropic, local transformers).  For M6 we return extractive summary
    using the top chunks' text.
    """
    source = db.query(Source).filter_by(id=source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    _check_workspace_membership(source.workspace_id, db, current_user)

    # TODO: In full M6, use an LLM to generate an abstractive summary.
    # For now, return extractive summary from Qdrant chunks.
    from app.ingestion.qdrant_store import QdrantSourceStore

    store = QdrantSourceStore()
    results = store.search_vectors(
        query_text="summarize this content",
        limit=3,
    )

    if not results:
        return {"source_id": source_id, "summary": "", "method": "extractive"}

    # Concatenate top chunks' text
    filtered = [
        point.get("payload", {}).get("text", "")
        for point in results
        if point.get("payload", {}).get("text")
    ]
    chunk_texts = filtered
    combined = " ".join(chunk_texts)

    # Very simple extractive summary: first sentence per chunk, truncated
    sentences = combined.replace("\n", " ").split(".")
    summary_sentences = [s.strip() for s in sentences if s.strip()][:5]
    summary = ". ".join(summary_sentences) + "." if summary_sentences else ""

    return {
        "source_id": source_id,
        "summary": summary,
        "method": "extractive",
        "chunks_used": len(results),
    }


@router.post("/{source_id}/ask", status_code=status.HTTP_200_OK)
def ask_question(
    source_id: str,
    question: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_workspace_membership),
):
    """Ask a question about a source using RAG over Qdrant vectors.

    Retrieves the most relevant chunks and returns an answer.  In a full
    implementation this would use an LLM with the retrieved context as RAG.
    For M6 we return extractive answers: the most relevant chunk text.
    """
    source = db.query(Source).filter_by(id=source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    _check_workspace_membership(source.workspace_id, db, current_user)

    from app.ingestion.qdrant_store import QdrantSourceStore

    store = QdrantSourceStore()
    results = store.search_vectors(
        query_text=question,
        limit=3,
    )

    if not results:
        return {
            "source_id": source_id,
            "question": question,
            "answer": "",
            "method": "extractive",
            "chunks_used": 0,
        }

    # Return the most relevant chunk's text as the extractive answer
    best = results[0]
    answer = best.get("payload", {}).get("text", "")

    return {
        "source_id": source_id,
        "question": question,
        "answer": answer,
        "method": "extractive",
        "chunks_used": len(results),
        "score": best.get("score", 0.0),
    }

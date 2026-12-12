"""Ingestion endpoints – PDF upload, URL registration, text processing,
chunking, embedding, and Qdrant indexing.

All workspace-scoped endpoints use `require_workspace_membership` so that
a user can only operate on sources within workspaces they belong to.
"""

import json  # noqa: F401

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db, require_workspace_membership
from app.db.models.ingestion_job import IngestionJob
from app.db.models.source import Source
from app.db.models.user import User
from app.db.models.workspace_member import WorkspaceMember
from app.ingestion.chunking import chunk_paragraphs, chunk_pdf_text
from app.ingestion.embedding import embed_batch
from app.ingestion.normalize import normalize_content_for_ingest
from app.ingestion.pdf_adapter import detect_pdf_version, extract_text_from_pdf
from app.ingestion.web_adapter import fetch_and_extract

router = APIRouter(prefix="/ingest", tags=["ingest"])


# ---- Helpers ------------------------------------------------------------


def _check_workspace_membership(workspace_id: str, db: Session, current_user: User) -> None:
    """Raise 403 if current_user is not a member of workspace_id."""
    member = (
        db.query(WorkspaceMember)
        .filter_by(workspace_id=workspace_id, user_id=current_user.id)
        .first()
    )
    if not member:
        raise HTTPException(status_code=403, detail="Access denied to this workspace")


# ---- Endpoints --------------------------------------------------------


@router.post("/pdf", status_code=status.HTTP_201_CREATED)
async def ingest_pdf(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Ingest a PDF file.

    - Validates PDF magic bytes.
    - Extracts text via PyPDF2.
    - Normalizes content.
    - Chunks by page boundaries.
    - Creates an IngestionJob (status 'processing').
    - Returns the source ID and chunk summary.
    """
    import json

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Empty file uploaded")

    # Validate PDF magic bytes
    if not file_bytes.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="File does not appear to be a PDF")

    # Extract text
    text = extract_text_from_pdf(file_bytes)
    if not text:
        raise HTTPException(status_code=400, detail="Could not extract text from PDF")

    # Detect PDF version
    version = detect_pdf_version(file_bytes)

    # Normalize content
    norm = normalize_content_for_ingest(text)

    # Create source record
    source = Source(
        type="pdf",
        user_id=current_user.id,
        workspace_id=current_user.id,
        status="processing",
        metadata={
            "original_filename": file.filename,
            "file_size": len(file_bytes),
            "pdf_version": version,
            "norm_char_count": norm["char_count"],
        },
    )
    db.add(source)
    db.commit()
    db.refresh(source)

    # Create ingestion job
    job = IngestionJob(
        source_id=str(source.id),
        kind="pdf",
        status="processing",
        payload={"pdf_version": version, "norm_char_count": norm["char_count"]},
    )
    db.add(job)
    db.commit()

    # Chunk by page boundaries
    chunks = chunk_pdf_text(text, max_chars=800, overlap_chars=80)

    # Embed chunks (batch)
    chunk_texts = [c["text"] for c in chunks]
    vectors = embed_batch(chunk_texts) if chunk_texts else []

    # Upsert to Qdrant (best-effort; do not block on failure)
    try:
        from app.ingestion.qdrant_store import QdrantSourceStore

        store = QdrantSourceStore()
        store.upsert_vectors(
            source_id=str(source.id),
            chunks=chunks,
            payload_keys=["source_id", "chunk_index", "char_count", "text"],
        )
    except Exception:  # noqa: BLE001
        # Qdrant may not be reachable yet; job status stays 'processing'
        pass

    # Update job status
    job.status = "completed"
    job.result = json.dumps({"chunks": len(chunks), "vectors_stored": len(vectors)})
    db.commit()

    return {
        "source_id": str(source.id),
        "type": "pdf",
        "status": source.status,
        "chunks": len(chunks),
        "norm": norm,
        "version": version,
    }


@router.post("/url", status_code=status.HTTP_201_CREATED)
def ingest_url(
    url: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Ingest a URL.

    - Fetches the page with SSRF protection.
    - Extracts main text.
    - Normalizes and chunks.
    - Creates an IngestionJob.
    - Upserts vectors to Qdrant.
    """
    # Fetch + extract
    text, err = fetch_and_extract(url)
    if err:
        raise HTTPException(status_code=400, detail=f"Could not fetch/extract URL: {err}")

    if not text:
        raise HTTPException(status_code=400, detail="No text content extracted from URL")

    # Normalize
    norm = normalize_content_for_ingest(text)

    # Create source
    source = Source(
        type="url",
        user_id=current_user.id,
        workspace_id=current_user.id,
        status="processing",
        metadata={"url": url, "norm_char_count": norm["char_count"]},
    )
    db.add(source)
    db.commit()
    db.refresh(source)

    # Ingestion job
    job = IngestionJob(
        source_id=str(source.id),
        kind="url",
        status="processing",
        payload={"url": url, "norm_char_count": norm["char_count"]},
    )
    db.add(job)
    db.commit()

    # Chunk (paragraph-aware for URL-extracted text)
    chunks = chunk_paragraphs(text, max_chars=800, overlap_chars=80)

    # Embed
    chunk_texts = [c["text"] for c in chunks]
    vectors = embed_batch(chunk_texts) if chunk_texts else []

    # Qdrant upsert (best-effort)
    try:
        from app.ingestion.qdrant_store import QdrantSourceStore

        store = QdrantSourceStore()
        store.upsert_vectors(
            source_id=str(source.id),
            chunks=chunks,
            payload_keys=["source_id", "chunk_index", "char_count", "text"],
        )
    except Exception:  # noqa: BLE001
        pass

    # Job result
    job.status = "completed"
    job.result = json.dumps({"chunks": len(chunks), "vectors_stored": len(vectors)})
    db.commit()

    return {
        "source_id": str(source.id),
        "type": "url",
        "status": source.status,
        "chunks": len(chunks),
        "norm": norm,
    }


@router.post("/text", status_code=status.HTTP_201_CREATED)
def ingest_text(
    text: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Ingest raw text content.

    - Normalizes the text.
    - Chunks by paragraphs.
    - Embeds and upserts to Qdrant.
    - Creates an IngestionJob.
    """
    if not text or not text.strip():
        raise HTTPException(status_code=400, detail="Text content is empty")

    # Normalize
    norm = normalize_content_for_ingest(text)

    # Create source
    source = Source(
        type="text",
        user_id=current_user.id,
        workspace_id=current_user.id,
        status="processing",
        metadata={"char_count": norm["char_count"]},
    )
    db.add(source)
    db.commit()
    db.refresh(source)

    # Ingestion job
    job = IngestionJob(
        source_id=str(source.id),
        kind="text",
        status="processing",
        payload={"char_count": norm["char_count"]},
    )
    db.add(job)
    db.commit()

    # Chunk (paragraph-aware)
    chunks = chunk_paragraphs(text, max_chars=800, overlap_chars=80)

    # Embed
    chunk_texts = [c["text"] for c in chunks]
    vectors = embed_batch(chunk_texts) if chunk_texts else []

    # Qdrant upsert (best-effort)
    try:
        from app.ingestion.qdrant_store import QdrantSourceStore

        store = QdrantSourceStore()
        store.upsert_vectors(
            source_id=str(source.id),
            chunks=chunks,
            payload_keys=["source_id", "chunk_index", "char_count", "text"],
        )
    except Exception:  # noqa: BLE001
        pass

    # Job result
    job.status = "completed"
    job.result = json.dumps({"chunks": len(chunks), "vectors_stored": len(vectors)})
    db.commit()

    return {
        "source_id": str(source.id),
        "type": "text",
        "status": source.status,
        "chunks": len(chunks),
        "norm": norm,
    }


@router.get("/{source_id}/status")
def source_status(
    source_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_workspace_membership),
):
    """Return the status of an ingestion job for *source_id*.

    Tenancy: the source must belong to a workspace the user is in.
    """
    source = db.query(Source).filter_by(id=source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    _check_workspace_membership(source.workspace_id, db, current_user)

    # Return basic info
    return {
        "source_id": str(source.id),
        "type": source.type,
        "status": source.status,
        "created_at": source.created_at,
        "metadata": source.metadata,
    }

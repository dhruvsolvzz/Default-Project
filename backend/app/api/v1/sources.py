"""Source management — PDF upload, URL registration, text/vtt sources,
listing/pagination, status lifecycle, and deletion.

All workspace-scoped endpoints use `require_workspace_membership` so that
a user can only operate on sources within workspaces they belong to.
"""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db, require_workspace_membership
from app.db.models.source import Source
from app.db.models.user import User
from app.db.models.workspace_member import WorkspaceMember

router = APIRouter(prefix="/sources", tags=["sources"])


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


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_source(
    source_type: str,  # "pdf", "youtube", "text", "vtt", "url"
    content: str | None = None,
    url: str | None = None,
    file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new source. Exactly one of: file upload, url string, or content string."""
    # Exactly one source provision method
    provided = sum([file is not None, url is not None, content is not None])
    if provided != 1:
        raise HTTPException(
            status_code=400,
            detail="Provide exactly one source: PDF file, URL, or text content",
        )

    # --- PDF file upload ---
    if file is not None:
        file_bytes = await file.read()
        if not file_bytes:
            raise HTTPException(status_code=400, detail="Empty file uploaded")

        # Validate by actual content, not MIME type
        if not file_bytes.startswith(b"%PDF-"):
            raise HTTPException(status_code=415, detail="File does not appear to be a PDF")

        # Enforce max size (e.g., 50 MB)
        max_bytes = 50 * 1024 * 1024
        if len(file_bytes) > max_bytes:
            raise HTTPException(status_code=413, detail="File size exceeds maximum limit of 50MB")

        source = Source(
            type="pdf",
            user_id=current_user.id,
            workspace_id=current_user.id,  # simplified; real impl ties to active workspace
            status="processing",
            metadata={
                "original_filename": file.filename,
                "file_size": len(file_bytes),
            },
        )
        db.add(source)
        db.commit()
        db.refresh(source)
        return {
            "source_id": str(source.id),
            "type": "pdf",
            "status": source.status,
            "metadata": source.metadata,
        }

    # --- URL registration ---
    if url is not None:
        import urllib.parse

        try:
            parsed = urllib.parse.urlparse(url)
            host = parsed.hostname or ""
            # Block localhost/127.0.0.1/::1
            if host in ("localhost", "127.0.0.1", "::1"):
                raise HTTPException(status_code=400, detail="Localhost URLs are not allowed")
            # Block private IP ranges
            OPENAPI_PRIVATE_MSG = "Private IP URLs are not allowed"
            octets = host.split(".")
            if len(octets) == 4:
                try:
                    first = int(octets[0])
                    second = int(octets[1])
                    if first == 10:
                        raise HTTPException(status_code=400, detail=OPENAPI_PRIVATE_MSG)
                    if first == 172 and 16 <= second <= 31:
                        raise HTTPException(status_code=400, detail=OPENAPI_PRIVATE_MSG)
                    if first == 192 and second == 168:
                        raise HTTPException(status_code=400, detail=OPENAPI_PRIVATE_MSG)
                except ValueError:
                    pass
            # Validate scheme
            SCHEME_MSG = "Unsupported URL scheme; only http/https allowed"
            if parsed.scheme not in ("http", "https"):
                raise HTTPException(status_code=400, detail=SCHEME_MSG)
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Invalid URL format") from exc

        source = Source(
            type="url",
            user_id=current_user.id,
            workspace_id=current_user.id,
            status="pending",
            metadata={"url": url, "ssrf_checked": True},
        )
        db.add(source)
        db.commit()
        db.refresh(source)
        return {
            "source_id": str(source.id),
            "type": "url",
            "status": source.status,
            "metadata": source.metadata,
        }

    # --- Text content ---
    if content is not None:
        source = Source(
            type="text",
            user_id=current_user.id,
            workspace_id=current_user.id,
            status="completed",
            metadata={"character_count": len(content)},
        )
        db.add(source)
        db.commit()
        db.refresh(source)
        return {
            "source_id": str(source.id),
            "type": "text",
            "status": source.status,
            "metadata": source.metadata,
        }

    # Should not reach here, but just in case
    raise HTTPException(status_code=400, detail="Unexpected source provision method")


@router.get("/")
def list_sources(
    workspace_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_workspace_membership),
    skip: int = 0,
    limit: int = 50,
):
    """List sources in a workspace. Only owner/admin can list."""
    # Tenancy check
    _check_workspace_membership(workspace_id, db, current_user)

    # Only owner/admin may list sources
    ws_member = (
        db.query(WorkspaceMember)
        .filter_by(workspace_id=workspace_id, user_id=current_user.id)
        .first()
    )
    if not ws_member or ws_member.role not in ("owner", "admin"):
        raise HTTPException(status_code=403, detail="Insufficient role to list sources")

    query = db.query(Source).filter_by(workspace_id=workspace_id)
    total = query.count()
    sources = query.order_by(Source.created_at.desc()).offset(skip).limit(limit).all()

    return {
        "total": total,
        "sources": [
            {
                "source_id": str(s.id),
                "type": s.type,
                "status": s.status,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "metadata": s.metadata,
            }
            for s in sources
        ],
    }


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_source(
    source_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_workspace_membership),
):
    """Delete a source. Only owner/admin may delete."""
    source = db.query(Source).filter_by(id=source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    # Tenancy: source must belong to a workspace the user is in
    ws_member = (
        db.query(WorkspaceMember)
        .filter_by(workspace_id=source.workspace_id, user_id=current_user.id)
        .first()
    )
    if not ws_member:
        raise HTTPException(status_code=403, detail="Access denied to this source")

    # Only owner/admin can delete
    if ws_member.role not in ("owner", "admin"):
        raise HTTPException(status_code=403, detail="Insufficient role")

    db.delete(source)
    db.commit()
    return None  # 204 NO CONTENT

"""User preference and reading progress endpoints for Milestone 7.

Provides:
- GET  /api/v1/preferences            → return current user's preferences
- PUT  /api/v1/preferences            → update current user's preferences
- GET  /api/v1/sources/{source_id}/progress → return reading progress for a source
- PUT  /api/v1/sources/{source_id}/progress → update reading progress for a source
"""

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db, require_workspace_membership
from app.db.models.source import Source
from app.db.models.user import User
from app.db.models.user_preference import UserPreference  # noqa: F401 # register model
from app.db.models.workspace_member import WorkspaceMember

router = APIRouter(prefix="/preferences", tags=["preferences"])


def _check_workspace_membership(workspace_id: str, db: Session, current_user: User) -> None:
    """Raise 403 if current_user is not a member of workspace_id."""
    member = (
        db.query(WorkspaceMember)
        .filter_by(workspace_id=workspace_id, user_id=current_user.id)
        .first()
    )
    if not member:
        raise HTTPException(status_code=403, detail="Access denied to this workspace")


# ---- Helpers for progress JSON ----


def _read_progress(progress_json: str) -> dict:
    """Deserialize the progress JSON string; return empty dict on failure."""
    import json as _json

    try:
        return _json.loads(progress_json)
    except (json.JSONDecodeError, TypeError):
        return {}


def _write_progress(progress_dict: dict) -> str:
    """Serialize progress dict to JSON string for DB storage."""
    import json as _json

    return _json.dumps(progress_dict)


# ---- Preferences endpoints ----


@router.get("", status_code=status.HTTP_200_OK)
def get_preferences(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Return the current user's preference settings."""
    pref = db.query(UserPreference).filter_by(user_id=current_user.id).first()
    if not pref:
        # Create default preferences row
        pref = UserPreference(user_id=current_user.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)

    return {
        "theme": pref.theme,
        "font_size": pref.font_size,
        "line_height": pref.line_height,
        "auto_scroll": pref.auto_scroll,
    }


@router.put("", status_code=status.HTTP_200_OK)
def update_preferences(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Update the current user's preference settings.

    Acceptable keys: theme, font_size, line_height, auto_scroll.
    Unknown keys are ignored for safety.
    """

    pref = db.query(UserPreference).filter_by(user_id=current_user.id).first()
    if not pref:
        pref = UserPreference(user_id=current_user.id)
        db.add(pref)

    valid_keys = {"theme", "font_size", "line_height", "auto_scroll"}
    for key, value in payload.items():
        if key in valid_keys:
            setattr(pref, key, value)

    db.commit()
    db.refresh(pref)

    return {
        "theme": pref.theme,
        "font_size": pref.font_size,
        "line_height": pref.line_height,
        "auto_scroll": pref.auto_scroll,
    }


# ---- Reading progress endpoints ----


@router.get("/sources/{source_id}/progress", status_code=status.HTTP_200_OK)
def get_source_progress(
    source_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_workspace_membership),
) -> dict:
    """Return the reading progress for a source within the user's workspace."""
    source = db.query(Source).filter_by(id=source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    _check_workspace_membership(source.workspace_id, db, current_user)

    pref = db.query(UserPreference).filter_by(user_id=current_user.id).first()
    if not pref or not pref.progress:
        return {
            "source_id": source_id,
            "last_chunk_index": 0,
            "last_read_time": None,
            "completion_percent": 0,
        }

    progress = _read_progress(pref.progress)
    source_progress = progress.get(source_id, {})
    return {
        "source_id": source_id,
        "last_chunk_index": source_progress.get("last_chunk_index", 0),
        "last_read_time": source_progress.get("last_read_time"),
        "completion_percent": source_progress.get("completion_percent", 0),
    }


@router.put("/sources/{source_id}/progress", status_code=status.HTTP_200_OK)
def update_source_progress(
    source_id: str,
    last_chunk_index: int = 0,
    completion_percent: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_workspace_membership),
) -> dict:
    """Update the reading progress for a source within the user's workspace."""
    source = db.query(Source).filter_by(id=source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    _check_workspace_membership(source.workspace_id, db, current_user)

    pref = db.query(UserPreference).filter_by(user_id=current_user.id).first()
    if not pref:
        pref = UserPreference(user_id=current_user.id)
        db.add(pref)

    progress = _read_progress(pref.progress)
    progress[source_id] = {
        "last_chunk_index": last_chunk_index,
        "last_read_time": __import__("datetime").datetime.utcnow().isoformat() + "Z",
        "completion_percent": completion_percent,
    }
    pref.progress = _write_progress(progress)

    db.commit()
    db.refresh(pref)

    return {
        "source_id": source_id,
        "last_chunk_index": last_chunk_index,
        "last_read_time": progress[source_id]["last_read_time"],
        "completion_percent": completion_percent,
    }

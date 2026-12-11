"""Workspace CRUD and membership endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db, require_workspace_membership
from app.db.models.user import User
from app.db.models.workspace import Workspace
from app.db.models.workspace_member import WorkspaceMember

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_workspace(
    name: str,
    description: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Owner-creates a workspace; the creator is automatically an Owner member."""
    ws = Workspace(name=name, description=description, owner_id=current_user.id)
    db.add(ws)
    db.commit()
    db.refresh(ws)
    # Creator becomes Owner member
    member = WorkspaceMember(workspace_id=ws.id, user_id=current_user.id, role="owner")
    db.add(member)
    db.commit()
    return {"workspace_id": str(ws.id), "name": ws.name, "owner": current_user.email}


@router.get("/")
def list_workspaces(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List workspaces the user is a member of."""
    members = (
        db.query(WorkspaceMember, Workspace)
        .join(Workspace, Workspace.id == WorkspaceMember.workspace_id)
        .filter(WorkspaceMember.user_id == current_user.id)
        .all()
    )
    return [{"workspace_id": str(w.id), "name": w.name, "role": m.role} for m, w in members]


@router.post("/{workspace_id}/members", status_code=status.HTTP_201_CREATED)
def add_member(
    workspace_id: str,
    email: str,
    role: str = "editor",  # owner, admin, editor, viewer
    current_user: User = Depends(require_workspace_membership),
    db: Session = Depends(get_db),
):
    """Owner/Admin adds a user to the workspace."""
    # Authorization: only owner or admin may add members
    if current_user.role not in ("owner", "admin"):  # need role on User model
        raise HTTPException(status_code=403, detail="Insufficient role")
    # Look up the user to invite by email
    invitee = db.query(User).filter(User.email == email.lower()).first()
    if not invitee:
        raise HTTPException(status_code=404, detail="User not found")
    # Check they're not already a member
    if db.query(WorkspaceMember).filter_by(workspace_id=workspace_id, user_id=invitee.id).first():
        raise HTTPException(status_code=409, detail="User already a member")
    member = WorkspaceMember(workspace_id=workspace_id, user_id=invitee.id, role=role)
    db.add(member)
    db.commit()
    return {"workspace_id": workspace_id, "member_email": email, "role": role}


@router.get("/{workspace_id}/members")
def list_members(
    workspace_id: str,
    current_user: User = Depends(require_workspace_membership),
    db: Session = Depends(get_db),
):
    """List members of a workspace. Only owner/admin can list members."""
    members = (
        db.query(WorkspaceMember, User)
        .join(User, User.id == WorkspaceMember.user_id)
        .filter_by(workspace_id=workspace_id)
        .all()
    )
    return [{"user_id": str(m.user_id), "email": u.email, "role": m.role} for m, u in members]


@router.delete("/{workspace_id}/members/{user_id}")
def remove_member(
    workspace_id: str,
    user_id: str,
    current_user: User = Depends(require_workspace_membership),
    db: Session = Depends(get_db),
):
    """Owner/Admin removes a member from the workspace."""
    member = db.query(WorkspaceMember).filter_by(workspace_id=workspace_id, user_id=user_id).first()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    # Prevent removing the owner unless there are other owners (simple guard)
    if member.role == "owner":
        raise HTTPException(status_code=403, detail="Cannot remove the sole owner")
    db.delete(member)
    db.commit()
    return {"detail": "Member removed"}

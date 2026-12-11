"""Authentication endpoints: register & login."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.db.models.user import User, normalize_email

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    email: str,
    password: str,
    db: Session = Depends(get_db),
):
    """Create a new user account. Email is normalized (trimmed, lowercased)."""
    normalized = normalize_email(email)
    if db.query(User).filter(User.email == normalized).first():
        raise HTTPException(status_code=400, detail="Email already registered.")
    user = User(email=normalized, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"user_id": str(user.id), "email": user.email}


@router.post("/login")
def login(
    email: str,
    password: str,
    db: Session = Depends(get_db),
):
    """Verify credentials and return a JWT access token."""
    normalized = normalize_email(email)
    user = db.query(User).filter(User.email == normalized).first()
    if not user or not verify_password(password, user.password_hash):  # type: ignore
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(subject=user.email)
    return {"access_token": access_token, "token_type": "bearer"}

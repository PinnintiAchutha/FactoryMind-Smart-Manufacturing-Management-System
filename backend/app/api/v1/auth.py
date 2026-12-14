"""Authentication API endpoints: login, register, refresh, profile, password change."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    get_user_permissions,
    hash_password,
    validate_password_strength,
    verify_password,
)
from app.models.auth import Role, User
from app.schemas.auth import (
    LoginRequest,
    PasswordChangeRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.schemas.common import StatusMessage
from app.services.audit_service import log_audit

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _serialize_user(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        role_id=user.role_id,
        factory_id=user.factory_id,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        role_name=user.role.name if user.role else None,
        role_display_name=user.role.display_name if user.role else None,
        permissions=get_user_permissions(user),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """Authenticate a user via username/email and password and return JWT tokens."""
    user = (
        db.query(User)
        .options(joinedload(User.role).joinedload(Role.permissions))
        .filter((User.username == payload.username) | (User.email == payload.username))
        .first()
    )
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")

    user.last_login_at = datetime.now(timezone.utc)
    log_audit(
        db,
        action="user_login",
        entity_type="user",
        entity_id=user.id,
        user_id=user.id,
        username=user.username,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(user)

    access_token = create_access_token(str(user.id), {"role": user.role.name if user.role else "employee"})
    refresh_token = create_refresh_token(str(user.id))
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, user=_serialize_user(user))


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    """Register a new standard employee account."""
    validate_password_strength(payload.password)
    existing = db.query(User).filter((User.username == payload.username) | (User.email == payload.email)).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username or email already exists")

    employee_role = db.query(Role).filter(Role.name == "employee").first()
    if not employee_role:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Default employee role missing")

    user = User(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role_id=employee_role.id,
        factory_id=payload.factory_id,
        is_active=True,
    )
    db.add(user)
    db.flush()
    log_audit(
        db,
        action="user_registered",
        entity_type="user",
        entity_id=user.id,
        user_id=user.id,
        username=user.username,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    user = (
        db.query(User)
        .options(joinedload(User.role).joinedload(Role.permissions))
        .filter(User.id == user.id)
        .first()
    )
    return _serialize_user(user)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshTokenRequest, db: Session = Depends(get_db)):
    """Exchange a valid refresh token for a fresh access/refresh token pair."""
    claims = decode_token(payload.refresh_token, expected_type="refresh")
    user_id = int(claims["sub"])
    user = (
        db.query(User)
        .options(joinedload(User.role).joinedload(Role.permissions))
        .filter(User.id == user_id)
        .first()
    )
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid user")
    access_token = create_access_token(str(user.id), {"role": user.role.name if user.role else "employee"})
    new_refresh = create_refresh_token(str(user.id))
    return TokenResponse(access_token=access_token, refresh_token=new_refresh, user=_serialize_user(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile and granted permissions."""
    return _serialize_user(current_user)


@router.get("/permissions")
def get_my_permissions(current_user: User = Depends(get_current_user)):
    """Return effective role metadata and sorted permission codes for the active user."""
    role_name = current_user.role.name if current_user.role else "employee"
    return {
        "username": current_user.username,
        "role_name": role_name,
        "role_display_name": current_user.role.display_name if current_user.role else "Employee",
        "is_super_admin": role_name == "super_admin",
        "permissions": get_user_permissions(current_user),
    }


@router.post("/change-password", response_model=StatusMessage)
def change_password(
    payload: PasswordChangeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Change the authenticated user's password."""
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    validate_password_strength(payload.new_password)
    current_user.hashed_password = hash_password(payload.new_password)
    log_audit(
        db,
        action="password_changed",
        entity_type="user",
        entity_id=current_user.id,
        user_id=current_user.id,
        username=current_user.username,
    )
    db.commit()
    return StatusMessage(message="Password updated successfully")

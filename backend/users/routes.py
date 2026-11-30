from math import ceil
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from library_backend.database import get_db_session
from library_backend.security.dependencies import (
    get_current_user,
    require_permission,
)
from library_backend.security.passwords import hash_password, verify_password
from library_backend.security.permissions import Permission
from library_backend.security.tokens import create_access_token
from library_backend.users.models import AuditLog, User
from backend.users.schemas import (
    AdminUserCreate,
    AdminUserUpdate,
    AuditEntry,
    AuditPage,
    EligibilityResponse,
    LoginRequest,
    ProfileUpdate,
    RegisterRequest,
    TokenResponse,
    UserPage,
    UserResponse,
)


router = APIRouter(prefix="/api/auth", tags=["Authentication"])

admin_router = APIRouter(prefix="/api/admin", tags=["Administration"])


@router.get("/health")
def auth_health() -> dict[str, str]:
    """Expose the authentication API health endpoint through the gateway."""
    return {"status": "healthy", "service": "users-api"}


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    session: Session = Depends(get_db_session),
) -> User:
    """Register a new student account."""
    existing_user = session.scalar(
        select(User).where(User.email == payload.email)
    )

    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        role="student",
        campus_id=payload.campus_id,
        is_active=True,
    )

    session.add(user)

    try:
        session.commit()
        session.refresh(user)
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None

    return user


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    session: Session = Depends(get_db_session),
) -> TokenResponse:
    """Authenticate a user and return an access token."""
    user = session.scalar(
        select(User).where(User.email == payload.email)
    )

    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(
        subject=str(user.id),
        role=user.role,
        settings=request.app.state.settings,
        campus=user.campus_id,
    )

    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
def get_me(
    user: User = Depends(get_current_user),
) -> User:
    """Return the currently authenticated user."""
    return user


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: ProfileUpdate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> User:
    """Change your own email and/or password (Part 1 scenario 1, "modify").

    Input: the current password plus a new email and/or new password.
    Output: the updated account. 403 if the current password is wrong,
    409 if the email is taken. The change is written to the audit log
    (field names only, never passwords) and reaches the standby before the
    request returns, because the Users DB replicates synchronously.
    """
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The current password is wrong.",
        )

    changed = []

    if payload.email is not None and payload.email != user.email:
        if session.scalar(select(User.id).where(User.email == payload.email)):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        user.email = payload.email
        changed.append("email")

    if payload.new_password is not None:
        user.password_hash = hash_password(payload.new_password)
        changed.append("password")

    if changed:
        session.add(
            AuditLog(
                actor_id=user.id,
                action="PROFILE_UPDATED",
                target_user_id=user.id,
                details={"changed": changed},
            )
        )

    return _commit_user(session, user)


@router.get("/users/lookup", response_model=UserResponse)
def lookup_user_by_email(
    email: str = Query(min_length=5, max_length=320),
    _: User = Depends(require_permission(Permission.USERS_READ)),
    session: Session = Depends(get_db_session),
) -> User:
    """Find an account by exact email, so a librarian can lend without the id. Staff only."""
    user = session.scalar(select(User).where(User.email == email.strip().lower()))

    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    return user


@router.get(
    "/users/{user_id}/eligibility",
    response_model=EligibilityResponse,
)
def get_borrowing_eligibility(
    user_id: UUID,
    _: User = Depends(require_permission(Permission.USERS_READ)),
    session: Session = Depends(get_db_session),
) -> EligibilityResponse:
    """Tell a campus API whether a user may currently borrow.

    Campus APIs call this before a loan, forwarding the librarian's token.
    """
    user = session.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    return EligibilityResponse(user_id=user.id, active=user.is_active)


@admin_router.get(
    "/health",
    dependencies=[
        Depends(require_permission(Permission.USERS_MANAGE))
    ],
)
def admin_health() -> dict[str, str]:
    """Expose a protected administration health endpoint."""
    return {"status": "healthy", "service": "users-admin"}


def _commit_user(session: Session, user: User) -> User:
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None

    session.refresh(user)

    return user


@admin_router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_user(
    payload: AdminUserCreate,
    admin: User = Depends(require_permission(Permission.USERS_MANAGE)),
    session: Session = Depends(get_db_session),
) -> User:
    """Create an account with any person role, e.g. a campus librarian."""
    if session.scalar(select(User).where(User.email == payload.email)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        id=uuid4(),
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        campus_id=payload.campus_id,
        is_active=True,
    )
    session.add(user)
    session.add(
        AuditLog(
            actor_id=admin.id,
            action="USER_CREATED",
            target_user_id=user.id,
            details={"email": user.email, "role": user.role, "campus_id": user.campus_id},
        )
    )

    return _commit_user(session, user)


@admin_router.get("/users", response_model=UserPage)
def admin_list_users(
    q: str | None = Query(default=None, min_length=1, max_length=320, description="Part of an email."),
    role: str | None = Query(default=None, pattern="^(student|librarian|admin)$"),
    campus_id: str | None = Query(default=None, pattern="^[ABC]$"),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_permission(Permission.USERS_MANAGE)),
    session: Session = Depends(get_db_session),
) -> UserPage:
    """List accounts, filtered by email, role, campus or active flag. Admins only."""
    statement = select(User)

    if q:
        statement = statement.where(User.email.contains(q.strip().lower(), autoescape=True))

    if role:
        statement = statement.where(User.role == role)

    if campus_id:
        statement = statement.where(User.campus_id == campus_id)

    if is_active is not None:
        statement = statement.where(User.is_active.is_(is_active))

    total = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    users = session.scalars(
        statement.order_by(User.email).offset((page - 1) * page_size).limit(page_size)
    ).all()

    return UserPage(
        items=[UserResponse.model_validate(user) for user in users],
        total=total,
        page=page,
        page_size=page_size,
        pages=ceil(total / page_size) if total else 0,
    )


@admin_router.get("/users/{user_id}", response_model=UserResponse)
def admin_get_user(
    user_id: UUID,
    _: User = Depends(require_permission(Permission.USERS_MANAGE)),
    session: Session = Depends(get_db_session),
) -> User:
    """One account by id. Admins only."""
    user = session.get(User, user_id)

    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    return user


@admin_router.patch("/users/{user_id}", response_model=UserResponse)
def admin_update_user(
    user_id: UUID,
    payload: AdminUserUpdate,
    admin: User = Depends(require_permission(Permission.USERS_MANAGE)),
    session: Session = Depends(get_db_session),
) -> User:
    """Change a user's role, campus or active flag.

    Tokens already issued keep their old claims until they expire.
    """
    user = session.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    changes = payload.model_dump(exclude_unset=True)

    if user.id == admin.id and (
        changes.get("is_active") is False
        or changes.get("role", user.role) != user.role
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Admins can't deactivate or demote themselves.",
        )

    diff = {
        field: [getattr(user, field), value]
        for field, value in changes.items()
        if getattr(user, field) != value
    }

    for field, value in changes.items():
        setattr(user, field, value)

    if user.role == "librarian" and user.campus_id is None:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A librarian needs a campus_id.",
        )

    if diff:
        session.add(
            AuditLog(
                actor_id=admin.id,
                action=_update_action(diff),
                target_user_id=user.id,
                details=diff,
            )
        )

    return _commit_user(session, user)


def _update_action(diff: dict) -> str:
    """Name the change the way an admin would look for it in the log."""
    if "is_active" in diff:
        return "USER_UNBLOCKED" if diff["is_active"][1] else "USER_BLOCKED"

    if "role" in diff:
        return "ROLE_CHANGED"

    return "USER_UPDATED"


@admin_router.get("/audit", response_model=AuditPage)
def list_audit_log(
    user_id: UUID | None = Query(default=None, description="Only entries about this user."),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    _: User = Depends(require_permission(Permission.USERS_MANAGE)),
    session: Session = Depends(get_db_session),
) -> AuditPage:
    """Newest audit entries first, optionally only those about one user."""
    statement = select(AuditLog)

    if user_id is not None:
        statement = statement.where(AuditLog.target_user_id == user_id)

    total = session.scalar(
        select(func.count()).select_from(statement.subquery())
    ) or 0
    rows = session.scalars(
        statement.order_by(AuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return AuditPage(
        items=[AuditEntry.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=ceil(total / page_size) if total else 0,
    )

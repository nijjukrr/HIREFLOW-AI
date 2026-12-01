import re

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from backend.app.api.deps import CurrentPrincipal, DbSession
from backend.app.core.security import create_access_token, hash_password, verify_password
from backend.app.db.models import Membership, Organization, Role, User
from backend.app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserResponse

router = APIRouter(prefix="/auth", tags=["authentication"])


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def issue_token(membership: Membership) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(
            user_id=membership.user_id,
            organization_id=membership.organization_id,
            role=membership.role.value,
        )
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: DbSession) -> TokenResponse:
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="Email is already registered")
    base_slug = slugify(payload.organization_name) or "organization"
    slug = base_slug
    suffix = 1
    while db.scalar(select(Organization).where(Organization.slug == slug)):
        suffix += 1
        slug = f"{base_slug}-{suffix}"
    organization = Organization(name=payload.organization_name, slug=slug)
    user = User(
        email=email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    db.add_all([organization, user])
    db.flush()
    membership = Membership(user=user, organization=organization, role=Role.owner)
    db.add(membership)
    db.commit()
    db.refresh(membership)
    return issue_token(membership)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: DbSession) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    membership = db.scalar(select(Membership).where(Membership.user_id == user.id))
    if membership is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Account is unavailable")
    return issue_token(membership)


@router.get("/me", response_model=UserResponse)
def me(principal: CurrentPrincipal, db: DbSession) -> UserResponse:
    membership = db.scalar(
        select(Membership).where(
            Membership.user_id == principal.user.id,
            Membership.organization_id == principal.organization_id,
        )
    )
    return UserResponse(
        id=principal.user.id,
        email=principal.user.email,
        full_name=principal.user.full_name,
        organization_id=principal.organization_id,
        organization_name=membership.organization.name,
        role=principal.role.value,
    )



from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.db import User, Role, UserRole
from database.session import get_db
from Routers.auth import get_current_user, hash_password


router = APIRouter(
    prefix="/users",
    tags=["Users"],
)


# --------------------------------------------------
# REQUEST / RESPONSE SCHEMAS
# --------------------------------------------------

class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=30)
    password: str = Field(min_length=8, max_length=128)
    role_names: list[str] = Field(min_length=1)
    organization_id: int | None = None
    is_verified: bool = False


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=30)
    is_verified: bool | None = None


class UserStatusUpdate(BaseModel):
    is_active: bool


class UserRoleResponse(BaseModel):
    role: str
    organization_id: int | None


class UserResponse(BaseModel):
    public_id: str
    full_name: str
    email: str | None
    phone: str | None
    is_active: bool
    is_verified: bool
    roles: list[UserRoleResponse]


# --------------------------------------------------
# ACCESS CONTROL
# --------------------------------------------------

def get_user_permissions(
    user_id: int,
    db: Session,
) -> list[tuple[str, int | None]]:

    records = db.execute(
        select(Role.name, UserRole.organization_id)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
    ).all()

    return [
        (record.name, record.organization_id)
        for record in records
    ]


def check_global_admin(
    current_user: User,
    db: Session,
) -> bool:

    permissions = get_user_permissions(current_user.id, db)

    return any(
        role in ("SUPER_ADMIN", "ADMIN")
        for role, _ in permissions
    )


def get_managed_organizations(
    current_user: User,
    db: Session,
) -> list[int]:

    permissions = get_user_permissions(current_user.id, db)

    return [
        organization_id
        for role, organization_id in permissions
        if role == "ORGANIZATION_ADMIN"
        and organization_id is not None
    ]


def check_user_access(
    target_user: User,
    current_user: User,
    db: Session,
) -> bool:

    if check_global_admin(current_user, db):
        return True

    managed_organizations = get_managed_organizations(
        current_user,
        db,
    )

    if not managed_organizations:
        return False

    target_permissions = get_user_permissions(
        target_user.id,
        db,
    )

    return any(
        organization_id in managed_organizations
        for _, organization_id in target_permissions
    )


def require_user_management_access(
    current_user: User,
    db: Session,
):
    if (
        not check_global_admin(current_user, db)
        and not get_managed_organizations(current_user, db)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to manage users.",
        )


# --------------------------------------------------
# RESPONSE HELPER
# --------------------------------------------------

def build_user_response(
    user: User,
    db: Session,
) -> UserResponse:

    permissions = get_user_permissions(user.id, db)

    return UserResponse(
        public_id=user.public_id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        is_active=user.is_active,
        is_verified=user.is_verified,
        roles=[
            UserRoleResponse(
                role=role,
                organization_id=organization_id,
            )
            for role, organization_id in permissions
        ],
    )


# --------------------------------------------------
# CREATE USER
# --------------------------------------------------

@router.post(
    "/",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_user(
    request: UserCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):

    require_user_management_access(current_user, db)

    if not request.email and not request.phone:
        raise HTTPException(
            status_code=400,
            detail="Either email or phone number is required.",
        )

    is_global_admin = check_global_admin(current_user, db)
    managed_organizations = get_managed_organizations(
        current_user,
        db,
    )

    if not is_global_admin:
        if (
            request.organization_id is None
            or request.organization_id not in managed_organizations
        ):
            raise HTTPException(
                status_code=403,
                detail="You can only create users in your organization.",
            )

        if any(role != "STAFF" for role in request.role_names):
            raise HTTPException(
                status_code=403,
                detail="Organization admins can only assign the STAFF role.",
            )

    email = request.email.strip().lower() if request.email else None
    phone = request.phone.strip() if request.phone else None

    if email:
        existing_email = db.scalar(
            select(User).where(User.email == email)
        )
        if existing_email:
            raise HTTPException(
                status_code=409,
                detail="Email address is already registered.",
            )

    if phone:
        existing_phone = db.scalar(
            select(User).where(User.phone == phone)
        )
        if existing_phone:
            raise HTTPException(
                status_code=409,
                detail="Phone number is already registered.",
            )

    role_names = list(dict.fromkeys(request.role_names))

    roles = db.scalars(
        select(Role).where(Role.name.in_(role_names))
    ).all()

    if len(roles) != len(role_names):
        raise HTTPException(
            status_code=400,
            detail="One or more supplied roles do not exist.",
        )

    if not is_global_admin and any(
        role.name != "STAFF" for role in roles
    ):
        raise HTTPException(
            status_code=403,
            detail="You cannot assign the requested role.",
        )

    if not is_global_admin and request.organization_id is None:
        raise HTTPException(
            status_code=400,
            detail="Organization ID is required.",
        )

    try:
        new_user = User(
            full_name=request.full_name.strip(),
            email=email,
            phone=phone,
            password_hash=hash_password(request.password),
            is_active=True,
            is_verified=request.is_verified,
        )

        db.add(new_user)
        db.flush()

        for role in roles:
            db.add(
                UserRole(
                    user_id=new_user.id,
                    role_id=role.id,
                    organization_id=request.organization_id,
                )
            )

        db.commit()
        db.refresh(new_user)

        return build_user_response(new_user, db)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="User or role assignment already exists.",
        )


# --------------------------------------------------
# LIST USERS
# --------------------------------------------------

@router.get(
    "/",
    response_model=list[UserResponse],
)
def get_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):

    require_user_management_access(current_user, db)

    if check_global_admin(current_user, db):
        users = db.scalars(
            select(User).order_by(User.id.desc())
        ).all()

    else:
        organization_ids = get_managed_organizations(
            current_user,
            db,
        )

        users = db.scalars(
            select(User)
            .join(UserRole, UserRole.user_id == User.id)
            .where(
                UserRole.organization_id.in_(organization_ids)
            )
            .distinct()
            .order_by(User.id.desc())
        ).all()

    return [
        build_user_response(user, db)
        for user in users
    ]


# --------------------------------------------------
# GET USER BY PUBLIC ID
# --------------------------------------------------

@router.get(
    "/{public_id}",
    response_model=UserResponse,
)
def get_user(
    public_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):

    target_user = db.scalar(
        select(User).where(User.public_id == public_id)
    )

    if target_user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    if not check_user_access(target_user, current_user, db):
        raise HTTPException(
            status_code=403,
            detail="You cannot access this user.",
        )

    return build_user_response(target_user, db)


# --------------------------------------------------
# UPDATE USER DETAILS
# --------------------------------------------------

@router.patch(
    "/{public_id}",
    response_model=UserResponse,
)
def update_user(
    public_id: str,
    request: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):

    target_user = db.scalar(
        select(User).where(User.public_id == public_id)
    )

    if target_user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    if not check_user_access(target_user, current_user, db):
        raise HTTPException(
            status_code=403,
            detail="You cannot update this user.",
        )

    if (
        request.is_verified is not None
        and not check_global_admin(current_user, db)
    ):
        raise HTTPException(
            status_code=403,
            detail="Only global admins can change verification status.",
        )

    updates = request.model_dump(exclude_unset=True)

    if "full_name" in updates and updates["full_name"] is not None:
        target_user.full_name = updates["full_name"].strip()

    if "email" in updates:
        email = updates["email"]
        email = email.strip().lower() if email else None

        if email:
            existing = db.scalar(
                select(User).where(
                    User.email == email,
                    User.id != target_user.id,
                )
            )
            if existing:
                raise HTTPException(
                    status_code=409,
                    detail="Email address is already registered.",
                )

        target_user.email = email

    if "phone" in updates:
        phone = updates["phone"]
        phone = phone.strip() if phone else None

        if phone:
            existing = db.scalar(
                select(User).where(
                    User.phone == phone,
                    User.id != target_user.id,
                )
            )
            if existing:
                raise HTTPException(
                    status_code=409,
                    detail="Phone number is already registered.",
                )

        target_user.phone = phone

    if "is_verified" in updates and updates["is_verified"] is not None:
        target_user.is_verified = updates["is_verified"]

    try:
        db.commit()
        db.refresh(target_user)

        return build_user_response(target_user, db)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Could not update user due to a data conflict.",
        )


# --------------------------------------------------
# ACTIVATE / DEACTIVATE USER
# --------------------------------------------------

@router.patch(
    "/{public_id}/status",
    response_model=UserResponse,
)
def update_user_status(
    public_id: str,
    request: UserStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):

    target_user = db.scalar(
        select(User).where(User.public_id == public_id)
    )

    if target_user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    if target_user.id == current_user.id:
        raise HTTPException(
            status_code=400,
            detail="You cannot deactivate your own account.",
        )

    if not check_user_access(target_user, current_user, db):
        raise HTTPException(
            status_code=403,
            detail="You cannot change this user's status.",
        )

    target_user.is_active = request.is_active

    db.commit()
    db.refresh(target_user)

    return build_user_response(target_user, db)

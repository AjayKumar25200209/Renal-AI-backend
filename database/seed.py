
import os

from dotenv import load_dotenv
from pwdlib import PasswordHash
from sqlalchemy import select

from database.db import User, Role, UserRole
from database.session import SessionLocal


load_dotenv()

password_hasher = PasswordHash.recommended()


def seed_initial_data():

    admin_name = os.getenv("BOOTSTRAP_ADMIN_NAME")
    admin_email = os.getenv("BOOTSTRAP_ADMIN_EMAIL")
    admin_phone = os.getenv("BOOTSTRAP_ADMIN_PHONE")
    admin_password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD")

    if not all([admin_name, admin_email, admin_password]):
        raise RuntimeError(
            "BOOTSTRAP_ADMIN_NAME, BOOTSTRAP_ADMIN_EMAIL "
            "and BOOTSTRAP_ADMIN_PASSWORD must be configured."
        )

    admin_email = admin_email.strip().lower()

    db = SessionLocal()

    try:
        # 1. Create default roles if they do not exist.

        default_roles = {
            "SUPER_ADMIN": "Global system administrator",
            "ADMIN": "Global administrator",
            "ORGANIZATION_ADMIN": "Organization administrator",
            "STAFF": "Organization staff member",
        }

        roles = {}

        for role_name, description in default_roles.items():

            role = db.scalar(
                select(Role).where(Role.name == role_name)
            )

            if role is None:
                role = Role(
                    name=role_name,
                    description=description,
                )
                db.add(role)
                db.flush()

            roles[role_name] = role

        # 2. Find the bootstrap administrator.

        admin = db.scalar(
            select(User).where(User.email == admin_email)
        )

        # 3. Create the administrator if this is the first setup.

        if admin is None:
            admin = User(
                full_name=admin_name.strip(),
                email=admin_email,
                phone=admin_phone.strip() if admin_phone else None,
                password_hash=password_hasher.hash(admin_password),
                is_active=True,
                is_verified=True,
            )

            db.add(admin)
            db.flush()

        # 4. Ensure the user has the global SUPER_ADMIN role.

        super_admin_role = roles["SUPER_ADMIN"]

        existing_assignment = db.scalar(
            select(UserRole).where(
                UserRole.user_id == admin.id,
                UserRole.role_id == super_admin_role.id,
                UserRole.organization_id.is_(None),
            )
        )

        if existing_assignment is None:
            db.add(
                UserRole(
                    user_id=admin.id,
                    role_id=super_admin_role.id,
                    organization_id=None,
                )
            )

        db.commit()

        print("Initial roles verified successfully.")
        print(f"Super Admin account: {admin_email}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

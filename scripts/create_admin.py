import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pwdlib import PasswordHash
from sqlalchemy import select


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
load_dotenv(PROJECT_ROOT / ".env")

from database.session import SessionLocal  # noqa: E402
from models.user import User  # noqa: E402


def main() -> None:
    name = os.getenv("BOOTSTRAP_ADMIN_NAME", "").strip()
    email = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "").strip().lower()
    phone = os.getenv("BOOTSTRAP_ADMIN_PHONE", "").strip() or None
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "")

    if not name or not email or len(password) < 12:
        raise SystemExit(
            "Set BOOTSTRAP_ADMIN_NAME, BOOTSTRAP_ADMIN_EMAIL, and a "
            "BOOTSTRAP_ADMIN_PASSWORD of at least 12 characters in .env."
        )

    with SessionLocal() as db:
        existing_user = db.scalar(select(User).where(User.email == email))
        if existing_user is not None:
            raise SystemExit(
                f"A user with email {email} already exists; no changes were made."
            )

        admin = User(
            full_name=name,
            email=email,
            phone=phone,
            password_hash=PasswordHash.recommended().hash(password),
            is_active=True,
            is_verified=True,
            is_admin=True,
        )
        db.add(admin)
        db.commit()
        print(f"Admin account created for {email}.")


if __name__ == "__main__":
    main()
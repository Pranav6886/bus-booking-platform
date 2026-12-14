"""Create an administrator account without putting credentials in source files.

Run after `alembic upgrade head` from the backend directory.
"""

import getpass

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.role import Role
from app.models.user import User
from app.models.user_roles import user_roles


def main() -> None:
    email = input("Administrator email: ").strip().lower()
    first_name = input("First name: ").strip()
    last_name = input("Last name: ").strip()
    password = getpass.getpass("Password (at least 8 characters): ")
    confirmation = getpass.getpass("Confirm password: ")

    if not email or not first_name or not last_name:
        raise SystemExit("Email and names are required.")
    if len(password) < 8:
        raise SystemExit("Password must contain at least 8 characters.")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")

    db = SessionLocal()
    try:
        if db.scalar(select(User.id).where(User.email == email)) is not None:
            raise SystemExit("An account with that email already exists.")
        role = db.scalar(select(Role).where(
            Role.role_name == "PLATFORM_ADMIN",
            Role.scope == "PLATFORM",
            Role.status == "ACTIVE",
        ))
        if role is None:
            raise SystemExit("Administrator role is missing. Run Alembic migrations first.")
        admin = User(
            first_name=first_name,
            last_name=last_name,
            email=email,
            password_hash=hash_password(password),
            account_type="ADMIN",
            status="ACTIVE",
        )
        db.add(admin)
        db.flush()
        db.execute(user_roles.insert().values(
            user_id=admin.id,
            role_id=role.id,
            account_type="ADMIN",
            scope="PLATFORM",
        ))
        db.commit()
        print(f"Administrator account created for {email}.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()

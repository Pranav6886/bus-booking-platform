import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.db.session import Base
from app.models.operator import Operator
from app.models.operator_staff import OperatorStaff
from app.models.role import Permission, Role, role_permissions
from app.models.user import User
from app.models.user_roles import user_roles
from app.core.security import hash_password
from app.services.auth_service import authenticate_operator


MIGRATION_PATH = Path(__file__).parents[1] / "migrations" / "versions" / "28a7f2d90c31_seed_platform_roles.py"
SPEC = importlib.util.spec_from_file_location("seed_platform_roles", MIGRATION_PATH)
MIGRATION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MIGRATION)
RESTRICT_PATH = Path(__file__).parents[1] / "migrations" / "versions" / "a4be0f795213_restrict_operator_document_upload.py"
RESTRICT_SPEC = importlib.util.spec_from_file_location("restrict_operator_document_upload", RESTRICT_PATH)
RESTRICT_MIGRATION = importlib.util.module_from_spec(RESTRICT_SPEC)
RESTRICT_SPEC.loader.exec_module(RESTRICT_MIGRATION)


class RoleMigrationTests(unittest.TestCase):
    def test_roles_permissions_and_existing_memberships_are_seeded_idempotently(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            owner = User(first_name="Owner", last_name="Test", email="owner@example.test", password_hash="x", account_type="OPERATOR", status="ACTIVE")
            admin = User(first_name="Admin", last_name="Test", email="admin@example.test", password_hash="x", account_type="ADMIN", status="ACTIVE")
            db.add_all([owner, admin]); db.flush()
            operator = Operator(primary_owner_id=owner.id, owner_account_type="OPERATOR", company_name="Migration Coach", status="APPROVED")
            db.add(operator)
            db.commit()

        with engine.begin() as connection:
            context = MigrationContext.configure(connection)
            with Operations.context(context):
                with patch.object(MIGRATION, "context", type("OnlineContext", (), {"is_offline_mode": lambda self: False})()):
                    MIGRATION.upgrade()
                    MIGRATION.upgrade()
                with patch.object(RESTRICT_MIGRATION, "context", type("OnlineContext", (), {"is_offline_mode": lambda self: False})()):
                    RESTRICT_MIGRATION.upgrade()
                    RESTRICT_MIGRATION.upgrade()

        with Session(engine) as db:
            operator_role = db.scalar(select(Role).where(Role.role_name == "OPERATOR_OWNER"))
            admin_role = db.scalar(select(Role).where(Role.role_name == "PLATFORM_ADMIN"))
            self.assertIsNotNone(operator_role)
            self.assertIsNotNone(admin_role)
            self.assertIsNotNone(db.execute(select(user_roles.c.user_id).where(
                user_roles.c.user_id == 1, user_roles.c.role_id == operator_role.id,
            )).first())
            self.assertIsNotNone(db.execute(select(user_roles.c.user_id).where(
                user_roles.c.user_id == 2, user_roles.c.role_id == admin_role.id,
            )).first())
            duplicate_permission_names = db.execute(
                select(Permission.permission_name)
                .group_by(Permission.permission_name)
                .having(func.count(Permission.id) > 1)
            ).all()
            self.assertEqual(duplicate_permission_names, [])
            self.assertGreater(db.scalar(select(func.count(role_permissions.c.permission_id))), 0)
            document_permission = db.scalar(select(Permission.id).where(Permission.permission_name == "OPERATOR_DOCUMENT_MANAGE"))
            self.assertIsNotNone(db.execute(select(role_permissions.c.role_id).where(
                role_permissions.c.role_id == operator_role.id,
                role_permissions.c.permission_id == document_permission,
            )).first())
            self.assertIsNone(db.execute(select(role_permissions.c.role_id).where(
                role_permissions.c.role_id != operator_role.id,
                role_permissions.c.permission_id == document_permission,
            )).first())
            staff_role = db.scalar(select(Role).where(Role.role_name == "OPERATOR_BOOKING_AGENT"))
            operator_id = db.scalar(select(Operator.id).where(Operator.company_name == "Migration Coach"))
            staff_user = User(first_name="Staff", last_name="Agent", email="staff@example.test", password_hash=hash_password("correct horse battery"), account_type="OPERATOR", status="ACTIVE")
            db.add(staff_user); db.flush()
            db.add(OperatorStaff(operator_id=operator_id, user_id=staff_user.id, role_id=staff_role.id, account_type="OPERATOR", scope="OPERATOR", status="ACTIVE"))
            db.commit()
            self.assertEqual(authenticate_operator(db, "staff@example.test", "correct horse battery").id, staff_user.id)
            self.assertIsNone(authenticate_operator(db, "staff@example.test", "wrong password"))
        engine.dispose()


if __name__ == "__main__":
    unittest.main()

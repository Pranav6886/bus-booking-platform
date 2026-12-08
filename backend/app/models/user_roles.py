
from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKeyConstraint,
    Integer,
    String,
    Table,
)

from app.db.session import Base


user_roles = Table(
    "user_roles",
    Base.metadata,

    Column("user_id", Integer, primary_key=True),
    Column("role_id", Integer, primary_key=True),
    Column("account_type", String(20), nullable=False),
    Column("scope", String(20), nullable=False),

    ForeignKeyConstraint(
        ["user_id", "account_type"],
        ["users.id", "users.account_type"],
        ondelete="RESTRICT",
        name="fk_user_roles_user_account_type",
    ),

    ForeignKeyConstraint(
        ["role_id", "scope"],
        ["roles.id", "roles.scope"],
        ondelete="RESTRICT",
        name="fk_user_roles_role_scope",
    ),

    CheckConstraint(
        "user_id > 0 AND role_id > 0",
        name="ck_user_roles_positive_ids",
    ),

    CheckConstraint(
        """
        (account_type = 'OPERATOR' AND scope = 'OPERATOR')
        OR
        (account_type = 'ADMIN' AND scope = 'PLATFORM')
        """,
        name="ck_user_roles_account_scope",
    ),
)

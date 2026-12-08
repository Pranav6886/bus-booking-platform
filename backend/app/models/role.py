from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Table,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", Integer, primary_key=True),
    Column("permission_id", Integer, primary_key=True),
    Column("scope", String(20), nullable=False),

    ForeignKeyConstraint(
        ["role_id", "scope"],
        ["roles.id", "roles.scope"],
        ondelete="RESTRICT",
        name="fk_role_permissions_role_scope",
    ),
    ForeignKeyConstraint(
        ["permission_id", "scope"],
        ["permissions.id", "permissions.scope"],
        ondelete="RESTRICT",
        name="fk_role_permissions_permission_scope",
    ),
    CheckConstraint(
        "role_id > 0 AND permission_id > 0",
        name="ck_role_permissions_positive_ids",
    ),
    CheckConstraint(
        "scope IN ('PLATFORM', 'OPERATOR')",
        name="ck_role_permissions_scope",
    ),
)


class Role(Base):
    __tablename__ = "roles"

    __table_args__ = (
        UniqueConstraint("role_name", "scope", name="uq_role_name_scope"),
        UniqueConstraint("id", "scope", name="uq_role_id_scope"),
        CheckConstraint(
            "scope IN ('PLATFORM', 'OPERATOR')",
            name="ck_role_scope",
        ),
        CheckConstraint(
            "length(trim(role_name)) > 0",
            name="ck_role_name_not_empty",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE')",
            name="ck_role_status",
        ),
        CheckConstraint(
            "description IS NULL OR length(trim(description)) > 0",
            name="ck_role_description_not_empty",
        ),
        Index("ix_role_scope_status", "scope", "status"),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    role_name: Mapped[str] = mapped_column(String(50), nullable=False)
    scope: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="ACTIVE", server_default="ACTIVE"
    )

    permissions = relationship(
        "Permission",
        secondary=role_permissions,
        back_populates="roles",
    )


class Permission(Base):
    __tablename__ = "permissions"

    __table_args__ = (
        UniqueConstraint("permission_name", name="uq_permission_name"),
        UniqueConstraint("id", "scope", name="uq_permission_id_scope"),
        CheckConstraint(
            "scope IN ('PLATFORM', 'OPERATOR')",
            name="ck_permission_scope",
        ),
        CheckConstraint(
            "length(trim(permission_name)) > 0",
            name="ck_permission_name_not_empty",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE')",
            name="ck_permission_status",
        ),
        CheckConstraint(
            "description IS NULL OR length(trim(description)) > 0",
            name="ck_permission_description_not_empty",
        ),
        
        Index("ix_permission_scope_status", "scope", "status"),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    permission_name: Mapped[str] = mapped_column(String(100), nullable=False)
    scope: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="ACTIVE", server_default="ACTIVE"
    )

    roles = relationship(
        "Role",
        secondary=role_permissions,
        back_populates="permissions",
    )
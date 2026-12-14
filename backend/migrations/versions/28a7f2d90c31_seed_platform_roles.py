"""Seed baseline platform roles and permissions.

Revision ID: 28a7f2d90c31
Revises: d705984cdc22
Create Date: 2026-12-12
"""

from alembic import context, op
import sqlalchemy as sa


revision = "28a7f2d90c31"
down_revision = "d705984cdc22"
branch_labels = None
depends_on = None


OPERATOR_PERMISSIONS = (
    "DASHBOARD_VIEW", "BUS_CREATE", "BUS_VIEW", "BUS_UPDATE", "BUS_STATUS_UPDATE",
    "ROUTE_CREATE", "ROUTE_VIEW", "ROUTE_UPDATE", "ROUTE_STATUS_UPDATE",
    "ROUTE_STOP_MANAGE", "ROUTE_FARE_MANAGE", "STOP_VIEW", "STOP_REQUEST",
    "TRIP_CREATE", "TRIP_VIEW", "TRIP_STATUS_UPDATE", "BOOKING_VIEW",
    "PAYMENT_VIEW", "REPORT_VIEW",
    "OPERATOR_STAFF_MANAGE", "OPERATOR_SETTINGS_MANAGE", "OPERATOR_POLICY_MANAGE",
    "OPERATOR_AMENITY_MANAGE", "OPERATOR_DOCUMENT_MANAGE",
)
STAFF_ROLE_PERMISSIONS = {
    "OPERATOR_MANAGER": tuple(name for name in OPERATOR_PERMISSIONS if name != "OPERATOR_DOCUMENT_MANAGE"),
    "OPERATOR_BOOKING_AGENT": ("DASHBOARD_VIEW", "TRIP_VIEW", "BOOKING_VIEW", "STOP_VIEW"),
    "OPERATOR_BOOKING_STAFF": ("DASHBOARD_VIEW", "TRIP_VIEW", "BOOKING_VIEW", "STOP_VIEW"),
    "OPERATOR_ACCOUNTANT": ("DASHBOARD_VIEW", "BOOKING_VIEW", "REPORT_VIEW"),
    "OPERATOR_FLEET_MANAGER": (
        "DASHBOARD_VIEW", "BUS_CREATE", "BUS_VIEW", "BUS_UPDATE", "BUS_STATUS_UPDATE",
        "ROUTE_CREATE", "ROUTE_VIEW", "ROUTE_UPDATE", "ROUTE_STATUS_UPDATE",
        "ROUTE_STOP_MANAGE", "ROUTE_FARE_MANAGE", "STOP_VIEW", "STOP_REQUEST",
        "TRIP_CREATE", "TRIP_VIEW", "TRIP_STATUS_UPDATE", "OPERATOR_AMENITY_MANAGE",
    ),
}
ADMIN_PERMISSIONS = (
    "OPERATOR_VIEW", "OPERATOR_APPROVE", "OPERATOR_REJECT", "OPERATOR_SUSPEND",
    "STOP_CREATE", "PLATFORM_STOP_VIEW", "STOP_REVIEW", "OPERATOR_STOP_REVIEW",
    "REFUND_PROCESS", "REFUND_VIEW", "PLATFORM_DASHBOARD_VIEW", "USER_VIEW",
    "USER_STATUS_UPDATE", "PLATFORM_BOOKING_VIEW", "PLATFORM_PAYMENT_VIEW", "PLATFORM_DATA_VIEW",
    "PLATFORM_DATA_MANAGE", "DOCUMENT_REVIEW", "AMENITY_MANAGE", "PLATFORM_CONFIG_MANAGE",
)


def _get_or_create_role(bind, roles, name, scope, description):
    role_id = bind.scalar(sa.select(roles.c.id).where(
        roles.c.role_name == name, roles.c.scope == scope,
    ))
    if role_id is None:
        bind.execute(roles.insert().values(
            role_name=name, scope=scope, description=description, status="ACTIVE",
        ))
        role_id = bind.scalar(sa.select(roles.c.id).where(
            roles.c.role_name == name, roles.c.scope == scope,
        ))
    return role_id


def _upgrade_offline():
    op.execute("""
        INSERT INTO roles (role_name, scope, description, status)
        VALUES ('OPERATOR_OWNER', 'OPERATOR', 'Full permissions for the operator account owner.', 'ACTIVE')
        ON DUPLICATE KEY UPDATE role_name = VALUES(role_name)
    """)
    op.execute("""
        INSERT INTO roles (role_name, scope, description, status)
        VALUES ('PLATFORM_ADMIN', 'PLATFORM', 'Platform-wide administration permissions.', 'ACTIVE')
        ON DUPLICATE KEY UPDATE role_name = VALUES(role_name)
    """)
    for role_name in STAFF_ROLE_PERMISSIONS:
        op.execute(f"""
            INSERT INTO roles (role_name, scope, description, status)
            VALUES ('{role_name}', 'OPERATOR', '{role_name.replace('_', ' ').title()}', 'ACTIVE')
            ON DUPLICATE KEY UPDATE role_name = VALUES(role_name)
        """)
    for name in OPERATOR_PERMISSIONS:
        op.execute(f"""
            INSERT INTO permissions (permission_name, scope, description, status)
            VALUES ('{name}', 'OPERATOR', '{name.replace('_', ' ').title()}', 'ACTIVE')
            ON DUPLICATE KEY UPDATE permission_name = VALUES(permission_name)
        """)
    for name in ADMIN_PERMISSIONS:
        op.execute(f"""
            INSERT INTO permissions (permission_name, scope, description, status)
            VALUES ('{name}', 'PLATFORM', '{name.replace('_', ' ').title()}', 'ACTIVE')
            ON DUPLICATE KEY UPDATE permission_name = VALUES(permission_name)
        """)
    for role_name, names in STAFF_ROLE_PERMISSIONS.items():
        for name in names:
            op.execute(f"""
                INSERT IGNORE INTO role_permissions (role_id, permission_id, scope)
                SELECT roles.id, permissions.id, 'OPERATOR'
                FROM roles CROSS JOIN permissions
                WHERE roles.role_name = '{role_name}' AND roles.scope = 'OPERATOR'
                  AND permissions.permission_name = '{name}' AND permissions.scope = 'OPERATOR'
            """)
    for name in OPERATOR_PERMISSIONS:
        op.execute(f"""
            INSERT IGNORE INTO role_permissions (role_id, permission_id, scope)
            SELECT roles.id, permissions.id, 'OPERATOR'
            FROM roles CROSS JOIN permissions
            WHERE roles.role_name = 'OPERATOR_OWNER' AND roles.scope = 'OPERATOR'
              AND permissions.permission_name = '{name}' AND permissions.scope = 'OPERATOR'
        """)
    for name in ADMIN_PERMISSIONS:
        op.execute(f"""
            INSERT IGNORE INTO role_permissions (role_id, permission_id, scope)
            SELECT roles.id, permissions.id, 'PLATFORM'
            FROM roles CROSS JOIN permissions
            WHERE roles.role_name = 'PLATFORM_ADMIN' AND roles.scope = 'PLATFORM'
              AND permissions.permission_name = '{name}' AND permissions.scope = 'PLATFORM'
        """)
    op.execute("""
        INSERT IGNORE INTO user_roles (user_id, role_id, account_type, scope)
        SELECT DISTINCT operators.primary_owner_id, roles.id, 'OPERATOR', 'OPERATOR'
        FROM operators
        JOIN users ON users.id = operators.primary_owner_id AND users.account_type = 'OPERATOR'
        JOIN roles ON roles.role_name = 'OPERATOR_OWNER' AND roles.scope = 'OPERATOR'
    """)
    op.execute("""
        INSERT IGNORE INTO user_roles (user_id, role_id, account_type, scope)
        SELECT users.id, roles.id, 'ADMIN', 'PLATFORM'
        FROM users
        JOIN roles ON roles.role_name = 'PLATFORM_ADMIN' AND roles.scope = 'PLATFORM'
        WHERE users.account_type = 'ADMIN' AND users.status = 'ACTIVE'
    """)


def upgrade():
    if context.is_offline_mode():
        _upgrade_offline()
        return
    bind = op.get_bind()
    roles = sa.table("roles",
        sa.column("id", sa.Integer), sa.column("role_name", sa.String),
        sa.column("scope", sa.String), sa.column("description", sa.String),
        sa.column("status", sa.String),
    )
    permissions = sa.table("permissions",
        sa.column("id", sa.Integer), sa.column("permission_name", sa.String),
        sa.column("scope", sa.String), sa.column("description", sa.String),
        sa.column("status", sa.String),
    )
    role_permissions = sa.table("role_permissions",
        sa.column("role_id", sa.Integer), sa.column("permission_id", sa.Integer),
        sa.column("scope", sa.String),
    )
    user_roles = sa.table("user_roles",
        sa.column("user_id", sa.Integer), sa.column("role_id", sa.Integer),
        sa.column("account_type", sa.String), sa.column("scope", sa.String),
    )
    users = sa.table("users",
        sa.column("id", sa.Integer), sa.column("account_type", sa.String),
        sa.column("status", sa.String),
    )
    operators = sa.table("operators",
        sa.column("primary_owner_id", sa.Integer),
    )

    operator_role_id = _get_or_create_role(
        bind, roles, "OPERATOR_OWNER", "OPERATOR", "Full permissions for the operator account owner.",
    )
    admin_role_id = _get_or_create_role(
        bind, roles, "PLATFORM_ADMIN", "PLATFORM", "Platform-wide administration permissions.",
    )
    staff_role_ids = {
        name: _get_or_create_role(bind, roles, name, "OPERATOR", name.replace("_", " ").title())
        for name in STAFF_ROLE_PERMISSIONS
    }

    role_permissions_to_add = []
    for name, scope, role_id in (
        [(name, "OPERATOR", operator_role_id) for name in OPERATOR_PERMISSIONS]
        + [(name, "PLATFORM", admin_role_id) for name in ADMIN_PERMISSIONS]
    ):
        permission_id = bind.scalar(sa.select(permissions.c.id).where(
            permissions.c.permission_name == name,
            permissions.c.scope == scope,
        ))
        if permission_id is None:
            conflicting_id = bind.scalar(sa.select(permissions.c.id).where(
                permissions.c.permission_name == name,
            ))
            if conflicting_id is not None:
                raise RuntimeError(f"Permission {name} already exists in a different scope; rename its platform/operator permission")
            bind.execute(permissions.insert().values(
                permission_name=name, scope=scope, description=name.replace("_", " ").title(), status="ACTIVE",
            ))
            permission_id = bind.scalar(sa.select(permissions.c.id).where(
                permissions.c.permission_name == name,
            ))
        existing = bind.scalar(sa.select(role_permissions.c.role_id).where(
            role_permissions.c.role_id == role_id,
            role_permissions.c.permission_id == permission_id,
            role_permissions.c.scope == scope,
        ))
        if existing is None:
            role_permissions_to_add.append({
                "role_id": role_id, "permission_id": permission_id, "scope": scope,
            })
    if role_permissions_to_add:
        bind.execute(role_permissions.insert(), role_permissions_to_add)

    for role_name, permission_names in STAFF_ROLE_PERMISSIONS.items():
        for permission_name in permission_names:
            permission_id = bind.scalar(sa.select(permissions.c.id).where(
                permissions.c.permission_name == permission_name,
                permissions.c.scope == "OPERATOR",
            ))
            existing = bind.scalar(sa.select(role_permissions.c.role_id).where(
                role_permissions.c.role_id == staff_role_ids[role_name],
                role_permissions.c.permission_id == permission_id,
                role_permissions.c.scope == "OPERATOR",
            ))
            if existing is None:
                bind.execute(role_permissions.insert().values(
                    role_id=staff_role_ids[role_name], permission_id=permission_id, scope="OPERATOR",
                ))

    # Backfill owner/admin memberships so existing accounts can use the same checks.
    membership_rows = []
    for user_id, in bind.execute(sa.select(operators.c.primary_owner_id).distinct()):
        exists = bind.scalar(sa.select(user_roles.c.user_id).where(
            user_roles.c.user_id == user_id,
            user_roles.c.role_id == operator_role_id,
            user_roles.c.scope == "OPERATOR",
        ))
        if exists is None:
            membership_rows.append({
                "user_id": user_id, "role_id": operator_role_id,
                "account_type": "OPERATOR", "scope": "OPERATOR",
            })
    for user_id, in bind.execute(sa.select(users.c.id).where(
        users.c.account_type == "ADMIN", users.c.status == "ACTIVE",
    )):
        exists = bind.scalar(sa.select(user_roles.c.user_id).where(
            user_roles.c.user_id == user_id,
            user_roles.c.role_id == admin_role_id,
            user_roles.c.scope == "PLATFORM",
        ))
        if exists is None:
            membership_rows.append({
                "user_id": user_id, "role_id": admin_role_id,
                "account_type": "ADMIN", "scope": "PLATFORM",
            })
    if membership_rows:
        bind.execute(user_roles.insert(), membership_rows)


def downgrade():
    # This migration adds baseline access records and backfills user memberships.
    # Keep them in place on downgrade so a migration rollback cannot revoke access.
    pass

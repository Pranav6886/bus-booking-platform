"""Keep operator document management owner-only.

Revision ID: a4be0f795213
Revises: f3a1c8b7d902
Create Date: 2026-12-14
"""

from alembic import context, op


revision = "a4be0f795213"
down_revision = "f3a1c8b7d902"
branch_labels = None
depends_on = None


def upgrade():
    statement = """
        DELETE FROM role_permissions
        WHERE scope = 'OPERATOR'
          AND permission_id = (
              SELECT permissions.id FROM permissions
              WHERE permissions.permission_name = 'OPERATOR_DOCUMENT_MANAGE'
                AND permissions.scope = 'OPERATOR'
          )
          AND role_id IN (
              SELECT roles.id FROM roles
              WHERE roles.scope = 'OPERATOR' AND roles.role_name <> 'OPERATOR_OWNER'
          )
    """
    if context.is_offline_mode():
        op.execute(statement)
        return
    op.execute(statement)


def downgrade():
    # Document access remains owner-only on downgrade as a safe default.
    pass

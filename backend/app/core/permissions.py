
from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.operator import Operator
from app.models.operator_staff import OperatorStaff
from app.models.role import Permission, Role, role_permissions
from app.models.user import User
from app.models.user_roles import user_roles
from app.api.auth import get_current_operator


def require_operator_permission(permission_name: str):
    """
    Verify that the authenticated operator has the requested permission.
    """

    def permission_checker(
        current_user: User = Depends(get_current_operator),
        db: Session = Depends(get_db),
    ):
        # Find the approved operator and the user's assigned role.
        owner_role = db.execute(
            select(Role.id, Operator.id.label("operator_id"))
            .join(
                user_roles,
                (user_roles.c.role_id == Role.id)
                & (user_roles.c.scope == Role.scope),
            )
            .join(
                Operator,
                Operator.primary_owner_id == user_roles.c.user_id,
            )
            .where(
                user_roles.c.user_id == current_user.id,
                user_roles.c.account_type == "OPERATOR",
                user_roles.c.scope == "OPERATOR",
                Role.role_name == "OPERATOR_OWNER",
                Role.scope == "OPERATOR",
                Role.status == "ACTIVE",
                Operator.status == "APPROVED",
            )
        ).first()

        if owner_role:
            role_id = owner_role.id
            operator_id = owner_role.operator_id
        else:
            staff_role = db.execute(
                select(
                    OperatorStaff.role_id,
                    OperatorStaff.operator_id,
                )
                .join(
                    Operator,
                    Operator.id == OperatorStaff.operator_id,
                )
                .join(
                    Role,
                    (Role.id == OperatorStaff.role_id)
                    & (Role.scope == OperatorStaff.scope),
                )
                .where(
                    OperatorStaff.user_id == current_user.id,
                    OperatorStaff.account_type == "OPERATOR",
                    OperatorStaff.scope == "OPERATOR",
                    OperatorStaff.status == "ACTIVE",
                    Operator.status == "APPROVED",
                    Role.status == "ACTIVE",
                )
            ).first()

            if staff_role is None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Active operator role not found",
                )

            role_id = staff_role.role_id
            operator_id = staff_role.operator_id

        # Check whether the role has the requested active permission.
        permission_exists = db.execute(
            select(Permission.id)
            .join(
                role_permissions,
                (role_permissions.c.permission_id == Permission.id)
                & (role_permissions.c.scope == Permission.scope),
            )
            .where(
                role_permissions.c.role_id == role_id,
                role_permissions.c.scope == "OPERATOR",
                Permission.permission_name == permission_name,
                Permission.scope == "OPERATOR",
                Permission.status == "ACTIVE",
            )
        ).first()

        if permission_exists is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission required: {permission_name}",
            )

        return {
            "user": current_user,
            "operator_id": operator_id,
            "role_id": role_id,
        }

    return permission_checker

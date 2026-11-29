from enum import StrEnum


class Role(StrEnum):
    """Roles a token can carry."""

    ADMIN = "admin"
    LIBRARIAN = "librarian"
    STUDENT = "student"
    # Other backend services (campus APIs and workers), never people.
    SERVICE = "service"


class Permission(StrEnum):
    """Permissions checked by the API dependencies; see ROLE_PERMISSIONS."""

    USERS_READ = "users:read"
    USERS_MANAGE = "users:manage"
    CATALOGUE_READ = "catalogue:read"
    CATALOGUE_MANAGE = "catalogue:manage"
    INVENTORY_READ = "inventory:read"
    INVENTORY_MANAGE = "inventory:manage"
    # Moving a copy to another campus for good (2PC). Admins only.
    INVENTORY_TRANSFER = "inventory:transfer"
    LOANS_READ = "loans:read"
    LOANS_MANAGE = "loans:manage"
    LOANS_BORROW = "loans:borrow"
    INTERNAL_SYNC = "internal:sync"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.ADMIN: frozenset(Permission),
    Role.LIBRARIAN: frozenset(
        {
            Permission.USERS_READ,
            Permission.CATALOGUE_READ,
            Permission.CATALOGUE_MANAGE,
            Permission.INVENTORY_READ,
            Permission.INVENTORY_MANAGE,
            Permission.LOANS_READ,
            Permission.LOANS_MANAGE,
        }
    ),
    Role.STUDENT: frozenset(
        {
            Permission.CATALOGUE_READ,
            Permission.INVENTORY_READ,
            Permission.LOANS_READ,
            Permission.LOANS_BORROW,
        }
    ),
    Role.SERVICE: frozenset({Permission.INTERNAL_SYNC}),
}


def has_permission(
    role: str | Role,
    permission: str | Permission,
) -> bool:
    """Return whether a role grants a specific permission."""
    try:
        normalized_role = Role(role)
        normalized_permission = Permission(permission)
    except ValueError:
        return False

    return normalized_permission in ROLE_PERMISSIONS[normalized_role]


def get_role_permissions(role: str | Role) -> frozenset[Permission]:
    """Return all permissions granted to a role."""
    try:
        normalized_role = Role(role)
    except ValueError:
        return frozenset()

    return ROLE_PERMISSIONS[normalized_role]

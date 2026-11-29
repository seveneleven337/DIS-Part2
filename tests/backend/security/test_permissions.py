from library_backend.security.permissions import (
    Permission,
    Role,
    get_role_permissions,
    has_permission,
)


def test_admin_has_all_permissions():
    for permission in Permission:
        assert has_permission(Role.ADMIN, permission)


def test_librarian_can_manage_catalogue_and_loans():
    assert has_permission(Role.LIBRARIAN, Permission.CATALOGUE_MANAGE)
    assert has_permission(Role.LIBRARIAN, Permission.LOANS_MANAGE)


def test_librarian_cannot_manage_users():
    assert not has_permission(Role.LIBRARIAN, Permission.USERS_MANAGE)


def test_student_can_borrow_books():
    assert has_permission(Role.STUDENT, Permission.LOANS_BORROW)


def test_student_cannot_manage_inventory():
    assert not has_permission(Role.STUDENT, Permission.INVENTORY_MANAGE)


def test_unknown_role_has_no_permissions():
    assert not has_permission("unknown", Permission.CATALOGUE_READ)
    assert get_role_permissions("unknown") == frozenset()


def test_unknown_permission_is_rejected():
    assert not has_permission(Role.ADMIN, "system:root")


def test_service_role_only_has_internal_sync():
    assert get_role_permissions(Role.SERVICE) == frozenset(
        {Permission.INTERNAL_SYNC}
    )


def test_people_roles_other_than_admin_lack_internal_sync():
    assert not has_permission(Role.LIBRARIAN, Permission.INTERNAL_SYNC)
    assert not has_permission(Role.STUDENT, Permission.INTERNAL_SYNC)

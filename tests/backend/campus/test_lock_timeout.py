"""A row lock that isn't free in time becomes a 409, not a 500 or a hang.

Real lock waits are tested on Postgres in tests/infrastructure; here the
database error is faked.
"""

import pytest
from sqlalchemy.exc import DBAPIError, OperationalError

from backend.campus.services import LoanWorkflowError, is_lock_timeout, lock_copy_by_barcode


class FakePgError(Exception):
    def __init__(self, sqlstate):
        super().__init__(sqlstate)
        self.sqlstate = sqlstate


class FakeSession:
    def __init__(self, error):
        self.error = error
        self.rolled_back = False

    def scalar(self, _statement):
        raise self.error

    def rollback(self):
        self.rolled_back = True


def db_error(sqlstate):
    return OperationalError("SELECT ... FOR UPDATE", {}, FakePgError(sqlstate))


def test_lock_timeout_is_recognised():
    assert is_lock_timeout(db_error("55P03"))
    assert not is_lock_timeout(db_error("40P01"))
    assert not is_lock_timeout(DBAPIError("x", {}, Exception("no sqlstate")))


def test_lock_timeout_turns_into_busy_409():
    session = FakeSession(db_error("55P03"))

    with pytest.raises(LoanWorkflowError) as caught:
        lock_copy_by_barcode(session, "A-000001")

    assert caught.value.status_code == 409
    assert session.rolled_back


def test_other_database_errors_are_not_hidden():
    with pytest.raises(OperationalError):
        lock_copy_by_barcode(FakeSession(db_error("08006")), "A-000001")

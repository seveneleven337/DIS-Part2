from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from library_backend.users.models import Base, User


def test_user_model_persists_user_with_default_values():
    engine = create_engine("sqlite:///:memory:")

    try:
        Base.metadata.create_all(engine)

        with Session(engine) as session:
            user = User(
                email="student@example.com",
                password_hash="$argon2id$test-hash",
                role="student",
            )
            session.add(user)
            session.commit()

            stored_user = session.scalar(
                select(User).where(User.email == "student@example.com")
            )

            assert stored_user is not None
            assert stored_user.id is not None
            assert stored_user.email == "student@example.com"
            assert stored_user.role == "student"
            assert stored_user.is_active is True
            assert stored_user.created_at is not None
    finally:
        engine.dispose()


def test_user_email_must_be_unique():
    from sqlalchemy.exc import IntegrityError

    engine = create_engine("sqlite:///:memory:")

    try:
        Base.metadata.create_all(engine)

        with Session(engine) as session:
            session.add(
                User(
                    email="duplicate@example.com",
                    password_hash="hash-one",
                    role="student",
                )
            )
            session.commit()

            session.add(
                User(
                    email="duplicate@example.com",
                    password_hash="hash-two",
                    role="student",
                )
            )

            try:
                session.commit()
            except IntegrityError:
                session.rollback()
            else:
                raise AssertionError("Expected unique email constraint.")
    finally:
        engine.dispose()


def _persist(user: User) -> User:
    engine = create_engine("sqlite:///:memory:")

    try:
        Base.metadata.create_all(engine)

        with Session(engine) as session:
            session.add(user)
            session.commit()
            session.refresh(user)

            return user
    finally:
        engine.dispose()


def test_user_campus_defaults_to_none():
    user = _persist(
        User(email="s@example.com", password_hash="hash", role="student")
    )

    assert user.campus_id is None


def test_librarian_with_campus_is_persisted():
    user = _persist(
        User(
            email="l@example.com",
            password_hash="hash",
            role="librarian",
            campus_id="B",
        )
    )

    assert user.campus_id == "B"


def test_librarian_requires_campus():
    import pytest
    from sqlalchemy.exc import IntegrityError

    with pytest.raises(IntegrityError):
        _persist(
            User(email="l@example.com", password_hash="hash", role="librarian")
        )


def test_unknown_campus_is_rejected():
    import pytest
    from sqlalchemy.exc import IntegrityError

    with pytest.raises(IntegrityError):
        _persist(
            User(
                email="s@example.com",
                password_hash="hash",
                role="student",
                campus_id="D",
            )
        )

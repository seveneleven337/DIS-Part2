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

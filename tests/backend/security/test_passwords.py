from library_backend.security.passwords import (
    hash_password,
    password_needs_rehash,
    verify_password,
)


def test_password_is_stored_as_argon2_hash():
    password = "correct-horse-battery-staple"

    password_hash = hash_password(password)

    assert password_hash != password
    assert password_hash.startswith("$argon2id$")
    assert verify_password(password, password_hash)


def test_password_verification_rejects_wrong_password():
    password_hash = hash_password("correct-password")

    assert not verify_password("wrong-password", password_hash)


def test_password_verification_rejects_empty_values():
    assert not verify_password("", "some-hash")
    assert not verify_password("some-password", "")


def test_hash_password_rejects_empty_password():
    try:
        hash_password("")
    except ValueError as error:
        assert str(error) == "Password cannot be empty."
    else:
        raise AssertionError("Expected ValueError.")


def test_current_password_hash_does_not_need_rehash():
    password_hash = hash_password("correct-password")

    assert not password_needs_rehash(password_hash)


def test_invalid_hash_needs_rehash():
    assert password_needs_rehash("not-an-argon2-hash")

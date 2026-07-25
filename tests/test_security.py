from app.core.security import hash_password, verify_password


def test_password_hash_uses_random_salt_and_verifies():
    password = "VeryStrong@123"
    first = hash_password(password)
    second = hash_password(password)
    assert first != second
    assert verify_password(password, first)
    assert verify_password(password, second)
    assert not verify_password("wrong-password", first)
    assert not verify_password(password, "invalid-hash")

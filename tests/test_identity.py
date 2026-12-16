import pytest

from app.identity import normalize_email, normalize_phone


def test_normalization():
    assert normalize_email(" A+B@EXAMPLE.ORG ") == "a+b@example.org"
    assert normalize_phone("98765 43210") == "+919876543210"
    assert normalize_phone("+1 (202) 555-0123") == "+12025550123"
    for value in ["02025550123", "91 98765 43210", "+00000000", "a"]:
        with pytest.raises(ValueError):
            normalize_phone(value)
    with pytest.raises(ValueError):
        normalize_email("no domain")

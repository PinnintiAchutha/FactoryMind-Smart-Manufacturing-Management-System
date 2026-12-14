"""Tests for enterprise password complexity policy and security utilities."""

import pytest
from fastapi import HTTPException

from app.core.security import validate_password_strength


def test_validate_password_strength_unit():
    validate_password_strength("FactoryMind@2026")
    for weak in ("short1A", "alllowercase123", "ALLUPPERCASE123", "NoDigitsHere!"):
        with pytest.raises(HTTPException) as exc:
            validate_password_strength(weak)
        assert exc.value.status_code == 400


def test_register_rejects_weak_password(client):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "username": "weak_user_1",
            "email": "weak1@factorymind.io",
            "full_name": "Weak User",
            "password": "weakpassword",
        },
    )
    assert res.status_code == 400

from datetime import date

import pytest
from django.conf import settings
from rest_framework.test import APIClient

from clinic.api.auth import tokens_match
from clinic.db.writer import Actor
from clinic.services.patients import create_patient

pytestmark = pytest.mark.django_db


def test_tokens_match_rejects_a_different_length() -> None:
    assert tokens_match("test-token", "test-token")
    assert not tokens_match("nope", "test-token")


def test_health_does_not_require_a_token() -> None:
    response = APIClient().get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_missing_and_wrong_tokens_are_rejected() -> None:
    payload = {"full_name": "Avery Quinn", "date_of_birth": "1990-04-12"}
    missing = APIClient().post("/api/patients/verify", payload, format="json")
    assert missing.status_code == 401
    assert missing.json()["error"] == "unauthorized"
    wrong = APIClient()
    wrong.credentials(HTTP_AUTHORIZATION="Bearer not-the-token")
    rejected = wrong.post("/api/patients/verify", payload, format="json")
    assert rejected.status_code == 401
    assert rejected.json()["error"] == "unauthorized"
    assert "not-the-token" not in rejected.content.decode()


def test_valid_token_verifies_a_patient() -> None:
    create_patient(
        full_name="Avery Quinn",
        date_of_birth=date(1990, 4, 12),
        phone="555-010-1001",
        actor=Actor.SEED,
    )
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {settings.CLINIC_API_TOKEN}")
    response = client.post(
        "/api/patients/verify",
        {"full_name": "Avery Quinn", "date_of_birth": "1990-04-12"},
        format="json",
    )
    assert response.status_code == 200
    assert response.json()["patient"]["full_name"] == "Avery Quinn"

from uuid import uuid4

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from library_backend.config import Settings
from library_backend.security.token_dependencies import (
    TokenPrincipal,
    get_token_principal,
)
from library_backend.security.tokens import create_access_token


def create_client() -> TestClient:
    app = FastAPI()
    app.state.settings = Settings(
        jwt_secret_key="test-only-secret-key-with-sufficient-length",
    )

    @app.get("/whoami")
    def whoami(
        principal: TokenPrincipal = Depends(get_token_principal),
    ) -> dict[str, str | None]:
        return {
            "user_id": str(principal.user_id),
            "role": principal.role,
            "campus": principal.campus,
        }

    return TestClient(app)


def test_principal_includes_campus_claim():
    client = create_client()
    user_id = uuid4()
    token = create_access_token(
        subject=str(user_id),
        role="librarian",
        settings=client.app.state.settings,
        campus="C",
    )

    response = client.get(
        "/whoami",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "user_id": str(user_id),
        "role": "librarian",
        "campus": "C",
    }


def test_principal_campus_is_none_without_claim():
    client = create_client()
    token = create_access_token(
        subject=str(uuid4()),
        role="student",
        settings=client.app.state.settings,
    )

    response = client.get(
        "/whoami",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["campus"] is None

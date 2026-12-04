"""Exercise the visit routes through the Lambda entry point."""

import json
from datetime import UTC, datetime
from unittest.mock import Mock
from uuid import UUID

import pytest
from aws_lambda_powertools.utilities.typing import LambdaContext

from src.functions.handler import handler
from src.functions.visit_management import endpoints
from src.modules.user_management.application import (
    UserForbiddenError,
    UserNotFoundError,
)
from src.modules.visit_management.application import VisitRepository
from src.modules.visit_management.application.record_visits import RecordVisitsUsecase
from src.modules.visit_management.domain import Visit


@pytest.fixture
def repository(monkeypatch: pytest.MonkeyPatch) -> Mock:
    rows: list[Visit] = []
    repository = Mock(spec=VisitRepository)
    repository.create_visit.side_effect = rows.append
    repository.list_visits.side_effect = lambda user_id: [
        row for row in rows if row.user_id == user_id
    ]
    usecase = RecordVisitsUsecase(
        repository, clock=Mock(now=Mock(return_value=datetime(2026, 1, 1, tzinfo=UTC)))
    )
    monkeypatch.setattr(endpoints, "get_visit_usecase", lambda: usecase)
    return repository


@pytest.fixture
def registration(monkeypatch: pytest.MonkeyPatch) -> Mock:
    registration = Mock()
    monkeypatch.setattr(endpoints, "get_current_user_usecase", lambda: registration)
    return registration


def _call(
    method: str,
    *,
    user: str | None = "user-1",
    body: object = None,
    claim_kind: str = "access",
) -> tuple[int, dict]:
    context: dict = {
        "stage": "$default",
        "http": {"method": method, "path": "/visits"},
    }
    if user is not None:
        context["authorizer"] = {
            "jwt": {"claims": {"sub": user, "token_use": claim_kind}}
        }
    response = handler(
        {
            "version": "2.0",
            "routeKey": f"{method} /visits",
            "rawPath": "/visits",
            "rawQueryString": "",
            "headers": {"content-type": "application/json"},
            "requestContext": context,
            "body": None if body is None else json.dumps(body),
            "isBase64Encoded": False,
        },
        LambdaContext(),
    )
    return response["statusCode"], json.loads(response["body"])


def test_registered_user_can_create_and_read_visit(
    repository: Mock, registration: Mock
) -> None:
    assert _call("GET") == (200, {"visits": []})

    status, visit = _call("POST", body={"prefectureId": 13})

    assert status == 201
    assert visit["prefectureId"] == 13
    assert UUID(visit["visitId"]).version == 7
    assert visit["createdAt"] == "2026-01-01T00:00:00+00:00"
    assert "userId" not in visit
    assert _call("GET") == (200, {"visits": [visit]})
    assert _call("GET", user="user-2") == (200, {"visits": []})


@pytest.mark.parametrize(
    "body",
    [
        None,
        [],
        {},
        {"prefectureId": 0},
        {"prefectureId": 48},
        {"prefectureId": "13"},
        {"prefectureId": True},
        {"prefectureId": 13, "userId": "different-user"},
    ],
)
def test_invalid_input_does_not_write(
    repository: Mock, registration: Mock, body: object
) -> None:
    assert _call("POST", body=body)[0] == 400
    repository.create_visit.assert_not_called()


@pytest.mark.parametrize("method", ["GET", "POST"])
@pytest.mark.parametrize("error", [UserForbiddenError, UserNotFoundError])
def test_unregistered_and_disabled_users_cannot_access_visits(
    repository: Mock, registration: Mock, method: str, error: type[Exception]
) -> None:
    registration.execute.side_effect = error
    assert _call(method, body={"prefectureId": 13})[0] == 403
    assert not repository.mock_calls


@pytest.mark.parametrize(("user", "token_use"), [(None, "access"), ("user-1", "id")])
def test_missing_claims_or_non_access_token_cannot_read_visits(
    repository: Mock, registration: Mock, user: str | None, token_use: str
) -> None:
    assert _call("GET", user=user, claim_kind=token_use)[0] == 401
    assert not repository.mock_calls
    registration.execute.assert_not_called()

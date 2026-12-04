"""Exercise the visit flow through the Lambda and DynamoDB Local."""

import json
import os
from collections.abc import Iterator
from typing import Any, cast
from uuid import uuid4

import pytest
from aws_lambda_powertools.utilities.typing import LambdaContext
from boto3.dynamodb.conditions import Key

from src.functions.handler import handler
from src.functions.user_management.create_user import dependencies as registration
from src.functions.user_management.get_current_user import dependencies as user_lookup
from src.functions.visit_management import dependencies as visits
from src.modules.shared.infra.dynamodb import DynamoDBContext, DynamoDBSettings


@pytest.fixture
def subject(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setenv(
        "DYNAMODB_ENDPOINT_URL",
        os.environ.get("DYNAMODB_ENDPOINT_URL", "http://localhost:8000"),
    )
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "local")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "local")
    monkeypatch.delenv("AWS_SESSION_TOKEN", raising=False)

    registration._get_usecase.cache_clear()
    user_lookup._get_usecase.cache_clear()
    visits.get_visit_usecase.cache_clear()
    # Test IDs are isolated from other integration tests and local users.
    user_id = f"visit-journey-{uuid4()}"
    resource = cast(Any, DynamoDBContext(DynamoDBSettings()).resource)
    visit_table = resource.Table(os.environ.get("VISIT_TABLE_NAME", "visit_table"))
    user_table = resource.Table(os.environ.get("USERS_TABLE_NAME", "users_table"))

    try:
        yield user_id
    finally:
        try:
            response = visit_table.query(
                KeyConditionExpression=Key("user_id").eq(user_id), ConsistentRead=True
            )
            for item in response["Items"]:
                visit_table.delete_item(
                    Key={"user_id": user_id, "visit_id": item["visit_id"]}
                )
            user_table.delete_item(Key={"user_id": user_id})
        finally:
            registration._get_usecase.cache_clear()
            user_lookup._get_usecase.cache_clear()
            visits.get_visit_usecase.cache_clear()


def _request(
    subject: str, method: str, path: str, body: dict | None = None
) -> tuple[int, str]:
    result = handler(
        {
            "version": "2.0",
            "routeKey": f"{method} {path}",
            "rawPath": path,
            "rawQueryString": "",
            "headers": {"content-type": "application/json"},
            "requestContext": {
                "stage": "$default",
                "http": {"method": method, "path": path},
                "authorizer": {
                    "jwt": {"claims": {"sub": subject, "token_use": "access"}}
                },
            },
            "body": json.dumps(body) if body is not None else None,
            "isBase64Encoded": False,
        },
        LambdaContext(),
    )
    return result["statusCode"], result["body"]


@pytest.mark.integration
def test_visit_persists_between_lambda_invocations(subject: str) -> None:
    assert _request(subject, "POST", "/users", {"accountName": "travel-test"})[0] == 201

    status, result = _request(subject, "POST", "/visits", {"prefectureId": 13})
    assert status == 201
    visit = json.loads(result)
    assert visit["prefectureId"] == 13

    visits.get_visit_usecase.cache_clear()  # Force a new repository and DB client.
    status, result = _request(subject, "GET", "/visits")

    assert status == 200
    assert json.loads(result) == {"visits": [visit]}

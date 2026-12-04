"""HTTP endpoint for registering the authenticated user."""

from base64 import b64decode

from aws_lambda_powertools import Logger
from aws_lambda_powertools.event_handler import Response
from aws_lambda_powertools.event_handler.exceptions import (
    BadRequestError,
    UnauthorizedError,
)
from aws_lambda_powertools.utilities.data_classes import APIGatewayProxyEventV2

from ....modules.user_management.application import UserAlreadyExistsError
from ....modules.user_management.domain import UserIdVo
from ....modules.user_management.domain.entities.value_objects import AccountNameVo
from ...auth.claims import get_auth_claims
from ...responses import error_response
from ..router import router
from .dependencies import _get_usecase
from .models import CreateUserRequest

logger = Logger(service="47log-backend")


def _parse_request(event: APIGatewayProxyEventV2) -> CreateUserRequest:
    """Decode the gateway payload and validate the public request schema."""
    body = event.body
    if body is None:
        raise BadRequestError("Bad request")

    try:
        payload = b64decode(body, validate=True) if event.is_base64_encoded else body
        return CreateUserRequest.model_validate_json(payload)
    except ValueError as error:
        raise BadRequestError("Bad request") from error


@router.post("/users")
def create_user() -> Response:
    """Register the current user with the API's HTTP response contract."""
    try:
        event = router.current_event
        claims = get_auth_claims(event)
        request = _parse_request(event)

        _get_usecase().execute(
            UserIdVo(claims.sub), AccountNameVo(request.account_name)
        )
        return Response(status_code=201, content_type="application/json", body="")
    except UnauthorizedError:
        return error_response(401, "Unauthorized")
    except BadRequestError:
        return error_response(400, "Bad request")
    except UserAlreadyExistsError:
        return error_response(409, "Conflict")
    except Exception:
        logger.exception("User registration request failed")
        return error_response(500, "Internal server error")

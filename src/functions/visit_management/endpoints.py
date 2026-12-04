"""HTTP entry points for the authenticated user's visit records."""

from base64 import b64decode

from aws_lambda_powertools import Logger
from aws_lambda_powertools.event_handler import Response
from aws_lambda_powertools.event_handler.exceptions import (
    BadRequestError,
    UnauthorizedError,
)
from aws_lambda_powertools.event_handler.router import APIGatewayHttpRouter
from pydantic import BaseModel, ConfigDict, Field

from ...modules.user_management.application import UserForbiddenError, UserNotFoundError
from ...modules.user_management.domain import UserIdVo
from ...modules.visit_management.application import VisitAlreadyExistsError
from ...modules.visit_management.domain import Prefecture, Visit
from ..auth.claims import get_auth_claims
from ..responses import error_response
from ..user_management.get_current_user.dependencies import (
    _get_usecase as get_current_user_usecase,
)
from .dependencies import get_visit_usecase

router = APIGatewayHttpRouter()
logger = Logger(service="47log-backend")


class CreateVisitRequest(BaseModel):
    """Only a prefecture code is accepted from the HTTP client."""

    model_config = ConfigDict(extra="forbid")

    prefecture_id: int = Field(alias="prefectureId", strict=True, ge=1, le=47)


def _enabled_user_id() -> str:
    event = router.current_event
    claims = get_auth_claims(event)
    if event.request_context.authorizer.jwt_claim.get("token_use") != "access":
        raise UnauthorizedError("Unauthorized")
    user_id = UserIdVo(claims.sub)
    get_current_user_usecase().execute(user_id)
    return user_id.value


def _prefecture_from_request() -> Prefecture:
    event = router.current_event
    body = event.body
    if body is None:
        raise BadRequestError("Bad request")
    try:
        payload = b64decode(body, validate=True) if event.is_base64_encoded else body
        request = CreateVisitRequest.model_validate_json(payload)
        return Prefecture(request.prefecture_id)
    except ValueError as error:
        raise BadRequestError("Bad request") from error


def _serialize_visit(visit: Visit) -> dict[str, str | int]:
    return {
        "visitId": str(visit.visit_id),
        "prefectureId": visit.prefecture.value,
        "createdAt": visit.created_at.isoformat(),
    }


@router.get("/visits")
def list_visits() -> Response:
    """List only the enabled caller's visits."""
    try:
        user_id = _enabled_user_id()
        visits = [_serialize_visit(v) for v in get_visit_usecase().list(user_id)]
        return Response(200, content_type="application/json", body={"visits": visits})
    except UnauthorizedError:
        return error_response(401, "Unauthorized")
    except UserNotFoundError, UserForbiddenError:
        return error_response(403, "Forbidden")
    except Exception:
        logger.exception("Visit listing failed")
        return error_response(500, "Internal server error")


@router.post("/visits")
def create_visit() -> Response:
    """Record one visit for the enabled caller."""
    try:
        user_id = _enabled_user_id()
        prefecture = _prefecture_from_request()
        visit = get_visit_usecase().create(user_id, prefecture)
        return Response(
            201, content_type="application/json", body=_serialize_visit(visit)
        )
    except UnauthorizedError:
        return error_response(401, "Unauthorized")
    except UserNotFoundError, UserForbiddenError:
        return error_response(403, "Forbidden")
    except BadRequestError:
        return error_response(400, "Bad request")
    except VisitAlreadyExistsError:
        return error_response(409, "Conflict")
    except Exception:
        logger.exception("Visit recording failed")
        return error_response(500, "Internal server error")

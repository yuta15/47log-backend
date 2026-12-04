"""Read and record visits for an authenticated user."""

from uuid import uuid7

from ...shared.domain import Clock
from ..domain import Prefecture, Visit
from .repositories.visit_repository import VisitRepository


class RecordVisitsUsecase:
    """Manage visits without depending on HTTP or DynamoDB."""

    def __init__(self, repository: VisitRepository, *, clock: Clock) -> None:
        self._repository = repository
        self._clock = clock

    def list(self, user_id: str) -> list[Visit]:
        return self._repository.list_visits(user_id)

    def create(self, user_id: str, prefecture: Prefecture) -> Visit:
        visit = Visit(
            user_id=user_id,
            visit_id=uuid7(),
            prefecture=prefecture,
            created_at=self._clock.now(),
        )
        self._repository.create_visit(visit)
        return visit

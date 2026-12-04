"""Dependencies for the visit endpoints."""

import os
from functools import cache

from ...modules.shared.infra.dynamodb import DynamoDBContext, DynamoDBSettings
from ...modules.shared.infra.utc_clock import UtcClock
from ...modules.visit_management.application.record_visits import RecordVisitsUsecase
from ...modules.visit_management.infra.dynamodb_visit_repository import (
    DynamoDBVisitRepository,
)


@cache
def get_visit_usecase() -> RecordVisitsUsecase:
    context = DynamoDBContext(DynamoDBSettings())
    repository = DynamoDBVisitRepository(
        context, table_name=os.environ.get("VISIT_TABLE_NAME", "visit_table")
    )
    return RecordVisitsUsecase(repository, clock=UtcClock())

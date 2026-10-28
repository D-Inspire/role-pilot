"""Command API (§B.9.1): natural language → typed interpretation; execution is a separate call."""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.commands import service
from app.core import ratelimit
from app.core.deps import DB, CurrentUser
from app.models.system import CommandLog
from app.schemas.jobs import CommandIn, CommandOut

router = APIRouter(tags=["commands"])


def _out(log: CommandLog) -> CommandOut:
    return CommandOut(command_id=log.id, parsed_intent=log.parsed_intent, target_job_id=log.target_job_id,
                      proposed_action=log.proposed_action, required_inputs=log.required_inputs,
                      confirmation_required=log.confirmation_required, policy_result=log.policy_result,
                      clarification_question=log.clarification_question, confidence=log.confidence,
                      status=log.status, result=log.result or {})


@router.post("/commands", response_model=CommandOut, status_code=201)
def interpret(body: CommandIn, db: DB, user: CurrentUser) -> CommandOut:
    """Interpret only — nothing runs until /commands/{id}/execute is called."""
    ratelimit.check(f"commands:{user.id}", 60, 60)
    return _out(service.handle(db, user, body.text))


@router.post("/commands/{command_id}/execute", response_model=CommandOut)
def execute(command_id: uuid.UUID, db: DB, user: CurrentUser) -> CommandOut:
    return _out(service.execute(db, user, service.get_log(db, user, command_id)))


@router.get("/commands/{command_id}", response_model=CommandOut)
def get(command_id: uuid.UUID, db: DB, user: CurrentUser) -> CommandOut:
    return _out(service.get_log(db, user, command_id))

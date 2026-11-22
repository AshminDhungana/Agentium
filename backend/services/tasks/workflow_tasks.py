"""
Celery tasks for the workflow engine.

  fire_reminder            — surface a deferred reminder notification
  execute_deferred_subtask — run a scheduled workflow sub-task after its countdown

Both tasks create their own DB sessions (NullPool) so they work safely inside
the Celery worker process, independent of FastAPI's request-scoped sessions.
"""
import asyncio
from datetime import datetime

from backend.celery_app import celery_app
from backend.services.structured_logging import (
    get_structured_logger,
    structured_log_context,
    timed_step,
    get_request_id,
)

logger = get_structured_logger(__name__)

# ---------------------------------------------------------------------------
# Shared helper — build a throw-away DB session inside a worker
# ---------------------------------------------------------------------------

def _make_session():
    """Make session.

    Reuses the worker's shared Celery session factory (NullPool) instead of
    building a throwaway engine on every task call.
    """
    from backend.services.tasks.task_executor import CelerySessionLocal
    return CelerySessionLocal()

# ---------------------------------------------------------------------------
# Task: fire_reminder
# ---------------------------------------------------------------------------

@celery_app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    name="agentium.tasks.workflow_tasks.fire_reminder",
)
def fire_reminder(
    self,
    message: str,
    workflow_id: str = None,
    _request_id: str = None,
    _task_id: str = None,
):
    """
    Surface a reminder by injecting an ExternalMessage into the first active
    channel. If no channel is available the reminder is logged only — the
    task still succeeds so the workflow record is not left in a failed state.
    """
    req_id = _request_id or get_request_id()
    celery_task_id = _task_id or (getattr(self.request, "id", None) if hasattr(self, "request") else None) or workflow_id

    with structured_log_context(request_id=req_id, task_id=celery_task_id, workflow_id=workflow_id):
        with timed_step(logger, "fire_reminder", workflow_id=workflow_id):
            db = _make_session()
            try:
                from backend.models.entities.channels import (
                    ExternalChannel, ExternalMessage, ChannelStatus,
                )

                channel = (
                    db.query(ExternalChannel)
                    .filter(ExternalChannel.status == ChannelStatus.ACTIVE)
                    .first()
                )

                if channel:
                    notif = ExternalMessage(
                        channel_id=channel.id,
                        sender_id="system",
                        sender_name="Agentium Scheduler",
                        content=f"🔔 Reminder: {message}",
                        status="received",
                    )
                    db.add(notif)
                    db.commit()
                    logger.info(
                        f"Delivered reminder via channel {channel.id}",
                        step="fire_reminder",
                        status="completed",
                        channel_id=channel.id,
                        workflow_id=workflow_id,
                    )
                else:
                    logger.warning(
                        "No active channel available for reminder",
                        step="fire_reminder",
                        status="completed",
                        channel_id=None,
                        workflow_id=workflow_id,
                    )

                return {"fired": True, "message": message, "workflow_id": workflow_id}

            except Exception as exc:
                db.rollback()
                logger.error(
                    f"Reminder delivery failed: {exc}",
                    step="fire_reminder",
                    status="failed",
                    workflow_id=workflow_id,
                    error=str(exc),
                )
                raise self.retry(exc=exc)
            finally:
                db.close()

# ---------------------------------------------------------------------------
# Task: execute_deferred_subtask
# ---------------------------------------------------------------------------

@celery_app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=120,
    name="agentium.tasks.workflow_tasks.execute_deferred_subtask",
)
def execute_deferred_subtask(
    self,
    workflow_id: str,
    intent: str,
    params: dict,
    _request_id: str = None,
    _task_id: str = None,
):
    """
    Execute a workflow sub-task that was deferred (e.g. 2-week follow-up).
    Runs the tool synchronously in a fresh event loop inside the worker,
    then updates the WorkflowSubTask record.
    """
    import backend.services.workflow_tools as workflow_tools

    req_id = _request_id or get_request_id()
    celery_task_id = _task_id or (getattr(self.request, "id", None) if hasattr(self, "request") else None) or workflow_id

    with structured_log_context(request_id=req_id, task_id=celery_task_id, workflow_id=workflow_id):
        with timed_step(logger, "execute_deferred_subtask", workflow_id=workflow_id, intent=intent):
            logger.info(
                f"Executing deferred subtask '{intent}' for workflow {workflow_id}",
                step="execute_deferred_subtask",
                status="started",
                workflow_id=workflow_id,
                intent=intent,
            )

            # Run the async tool in a dedicated event loop
            loop = asyncio.new_event_loop()
            try:
                result = loop.run_until_complete(
                    workflow_tools.execute(intent, params, context={})
                )
            except Exception as exc:
                logger.error(
                    f"Deferred tool '{intent}' failed: {exc}",
                    step="execute_deferred_subtask",
                    status="failed",
                    workflow_id=workflow_id,
                    intent=intent,
                    error=str(exc),
                )
                raise self.retry(exc=exc)
            finally:
                loop.close()

            # Persist result
            db = _make_session()
            try:
                from backend.models.entities.workflow import WorkflowSubTask, WorkflowExecution

                sub = db.query(WorkflowSubTask).filter_by(
                    workflow_id=workflow_id, intent=intent
                ).first()
                if sub:
                    sub.status = "completed"
                    sub.result = result
                    sub.completed_at = datetime.utcnow()
                    db.commit()

                # Refresh workflow context_data
                wf = db.query(WorkflowExecution).filter_by(
                    workflow_id=workflow_id
                ).first()
                if wf:
                    ctx = dict(wf.context_data or {})
                    ctx[intent] = result
                    wf.context_data = ctx
                    db.commit()

                logger.info(
                    f"Completed deferred subtask '{intent}' for workflow {workflow_id}",
                    step="execute_deferred_subtask",
                    status="completed",
                    workflow_id=workflow_id,
                    intent=intent,
                )
                return result

            except Exception as exc:
                db.rollback()
                logger.error(
                    f"DB update failed for deferred subtask '{intent}': {exc}",
                    step="execute_deferred_subtask",
                    status="failed",
                    workflow_id=workflow_id,
                    intent=intent,
                    error=str(exc),
                )
                raise self.retry(exc=exc)
            finally:
                db.close()

# core/tasks.py
import logging

from celery import shared_task

from . import request_log_retention

logger = logging.getLogger(__name__)


@shared_task
def scrub_old_request_bodies():
    """
    Runs daily (config/celery.py). Sets request_body and response_body to NULL on every core.ApiRequestLog row older than
    settings.REQUEST_BODY_RETENTION_DAYS. The rows are kept. Batched, idempotent, logs only a count.
    """
    cleared = request_log_retention.scrub_old()
    logger.info('[REQUEST LOG] Emptied the bodies of %s request log rows past retention.', cleared)
    return cleared

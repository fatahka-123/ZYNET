try:
    from celery import shared_task
except ImportError:
    def shared_task(fn):
        return fn

from . import services


@shared_task
def detect_offline_sites():
    return services.detect_offline_sites()


@shared_task
def import_usage():
    return services.import_usage_from_radacct()


@shared_task
def import_live_sessions():
    return services.import_live_sessions()

try:
    from celery import shared_task
except ImportError:  # Celery optional in development
    def shared_task(fn):
        return fn

from . import services


@shared_task
def expire_subscriptions():
    return services.expire_subscriptions()


@shared_task
def resume_due_pauses():
    return services.resume_due_pauses()


@shared_task
def offpeak_boost_start():
    return services.offpeak_boost(True)


@shared_task
def offpeak_boost_end():
    return services.offpeak_boost(False)


@shared_task
def start_due_pauses():
    return services.start_due_pauses()


@shared_task
def collect_instalments():
    return services.collect_instalments()

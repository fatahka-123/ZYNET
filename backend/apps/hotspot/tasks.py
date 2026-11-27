try:
    from celery import shared_task
except ImportError:
    def shared_task(fn):
        return fn

from .services import expire_vouchers as _expire


@shared_task
def expire_vouchers():
    return _expire()


@shared_task
def update_voucher_usage():
    from .services import update_voucher_usage as _u

    return _u()

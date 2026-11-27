from django.db import transaction
from django.utils import timezone

from apps.audit.models import audit
from apps.billing.services import activate_from_wallet, get_or_create_subscription
from apps.notifications.services import notify

from .models import Device, InstallationJob


@transaction.atomic
def complete_job(job, technician, cpe_serial="", router_serial="", signal_dbm=None, ccq=None, notes=""):
    """
    Finishing an installation does the paperwork automatically: devices are assigned to the customer,
    the customer is linked to the tower, the network account is created and, if they've already paid,
    the internet switches on.
    """
    job = InstallationJob.objects.select_for_update().get(pk=job.pk)
    if job.status == InstallationJob.Status.DONE:
        return job
    customer = job.customer
    for serial, field in ((cpe_serial, "cpe"), (router_serial, "router")):
        if serial:
            dev = Device.objects.select_for_update().filter(serial=serial.strip()).first()
            if not dev:
                raise ValueError(f"Device {serial} is not in inventory. Scan it in first.")
            if dev.status == Device.Status.INSTALLED and dev.customer_id != customer.pk:
                raise ValueError(f"Device {serial} is already installed for another customer.")
            dev.status, dev.customer, dev.site, dev.holder = Device.Status.INSTALLED, customer, job.site, None
            dev.save()
            setattr(job, field, dev)
    job.signal_dbm, job.ccq_percent = signal_dbm, ccq
    job.notes = (job.notes + "\n" + notes).strip() if notes else job.notes
    job.status, job.completed_at = InstallationJob.Status.DONE, timezone.now()
    job.save()
    if job.site_id:
        customer.site = job.site
        customer.save(update_fields=["site"])
    if job.kind == InstallationJob.Kind.INSTALL:
        plan = job.plan or customer.preferred_plan
        if plan:
            get_or_create_subscription(customer, plan)
            activate_from_wallet(customer, plan)
        notify(customer, "installed", "Your Zynet installation is complete. Welcome aboard! "
                                      "Open the app any time to see your plan, pay, or get help.")
    if job.ticket_id:
        job.ticket.status = "resolved"
        job.ticket.save(update_fields=["status", "updated_at"])
    audit("job.completed", f"job:{job.pk}", {"customer": customer.account_number, "signal": signal_dbm}, actor=technician)
    return job

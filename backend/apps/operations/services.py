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
                # A new unit the store hasn't registered yet: add it now rather than blocking the install on site.
                dev = Device.objects.create(serial=serial.strip()[:60], kind=field, notes="Added by technician at installation")
                audit("device.added_at_install", dev.serial, {"job": job.pk}, actor=technician)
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
    if signal_dbm is not None:
        from apps.network.models import CustomerLink

        link, _ = CustomerLink.objects.get_or_create(customer=customer)
        link.signal_dbm, link.ccq_percent, link.signal_at = signal_dbm, ccq, timezone.now()
        if job.cpe and job.cpe.mac_address:
            link.cpe_mac = job.cpe.mac_address.upper()
        if link.job_opened_id == job.pk:
            link.job_opened = None
        link.save()
    audit("job.completed", f"job:{job.pk}", {"customer": customer.account_number, "signal": signal_dbm}, actor=technician)
    return job


def auto_assign(job):
    """Give an unassigned job to the active technician with the fewest open jobs, and tell them by SMS."""
    from django.db.models import Count, Q

    from apps.accounts.models import User
    from apps.notifications.services import _sms_backend

    if job.technician_id:
        return job.technician
    tech = (User.objects.filter(role="technician", is_active=True)
            .annotate(open_jobs=Count("jobs", filter=~Q(jobs__status__in=["done", "cancelled"])))
            .order_by("open_jobs", "last_login").first())
    if not tech:
        return None
    job.technician, job.status = tech, InstallationJob.Status.ASSIGNED
    job.save(update_fields=["technician", "status"])
    if tech.phone:
        when = timezone.localtime(job.scheduled_for).strftime("%a %d %b %H:%M") if job.scheduled_for else "soon"
        _sms_backend().send(tech.phone, f"Zynet: new {job.get_kind_display().lower()} job #{job.pk} for {job.customer.full_name}, {when}. "
                                        "Open the technician app for details.")
    audit("job.auto_assigned", f"job:{job.pk}", {"technician": tech.username})
    return tech

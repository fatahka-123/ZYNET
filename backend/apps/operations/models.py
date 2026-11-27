import uuid

from django.conf import settings
from django.db import models

from apps.customers.models import Customer
from apps.network.models import Site
from apps.plans.models import Plan


class Device(models.Model):
    """Every CPE, router and access point, tracked by serial (printed as a QR code on the box)."""

    class Kind(models.TextChoices):
        CPE = "cpe", "Outdoor CPE"
        ROUTER = "router", "Wi-Fi router"
        AP = "ap", "Sector / access point"
        SWITCH = "switch", "Switch"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        IN_STOCK = "in_stock", "In stock"
        WITH_TECH = "with_tech", "With technician"
        INSTALLED = "installed", "Installed"
        FAULTY = "faulty", "Faulty"
        RETURNED = "returned", "Returned to supplier"

    serial = models.CharField(max_length=60, unique=True)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    model = models.CharField(max_length=60, blank=True)
    mac_address = models.CharField(max_length=17, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.IN_STOCK, db_index=True)
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL, related_name="devices")
    site = models.ForeignKey(Site, null=True, blank=True, on_delete=models.SET_NULL, related_name="devices")
    holder = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    is_managed = models.BooleanField(default=False)  # Zynet-managed router (TR-069 / GenieACS)
    notes = models.CharField(max_length=255, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.kind} {self.serial}"


class InstallationJob(models.Model):
    class Kind(models.TextChoices):
        INSTALL = "install", "New installation"
        REPAIR = "repair", "Repair visit"
        SURVEY = "survey", "Site survey"
        RELOCATE = "relocate", "Relocation"

    class Status(models.TextChoices):
        NEW = "new", "New"
        ASSIGNED = "assigned", "Assigned"
        EN_ROUTE = "en_route", "On the way"
        ON_SITE = "on_site", "On site"
        DONE = "done", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="jobs")
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.INSTALL)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.NEW, db_index=True)
    technician = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="jobs")
    plan = models.ForeignKey(Plan, null=True, blank=True, on_delete=models.SET_NULL)
    site = models.ForeignKey(Site, null=True, blank=True, on_delete=models.SET_NULL)
    ticket = models.ForeignKey("support.Ticket", null=True, blank=True, on_delete=models.SET_NULL)
    scheduled_for = models.DateTimeField(null=True, blank=True)
    address = models.CharField(max_length=255, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    notes = models.TextField(blank=True)
    cpe = models.ForeignKey(Device, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    router = models.ForeignKey(Device, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    signal_dbm = models.IntegerField(null=True, blank=True)
    ccq_percent = models.PositiveIntegerField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["scheduled_for", "-created_at"]


def job_photo_path(instance, filename):
    return f"jobs/{instance.job_id}/{uuid.uuid4().hex}.jpg"


class JobPhoto(models.Model):
    job = models.ForeignKey(InstallationJob, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to=job_photo_path)
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True)


class SiteCheck(models.Model):
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="checks")
    technician = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    power_ok = models.BooleanField(default=True)
    battery_percent = models.PositiveIntegerField(null=True, blank=True)
    links_ok = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    at = models.DateTimeField(auto_now_add=True)


class WifiChangeRequest(models.Model):
    """
    Customer changes to their home Wi-Fi (name, password, guest network). Applied to Zynet-managed
    routers by the ACS (GenieACS over TR-069); status shows the customer when it is done.
    """

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="wifi_requests")
    device = models.ForeignKey(Device, on_delete=models.CASCADE)
    ssid = models.CharField(max_length=32, blank=True)
    password_set = models.BooleanField(default=False)  # the password itself is sent to the ACS, never stored
    guest_enabled = models.BooleanField(null=True)
    status = models.CharField(max_length=10, default="queued")  # queued, applied, failed
    created_at = models.DateTimeField(auto_now_add=True)

from django.db import models


def _token():
    import secrets

    return secrets.token_urlsafe(24)


class Site(models.Model):
    """A network location: core site, tower or hotspot."""

    class Kind(models.TextChoices):
        CORE = "core", "Core site (uplink + core router)"
        TOWER = "tower", "Tower / sector"
        HOTSPOT = "hotspot", "Public hotspot"

    name = models.CharField(max_length=80)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    router_ip = models.GenericIPAddressField(null=True, blank=True)  # reachable over VPN only
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    is_online = models.BooleanField(default=True)
    coverage_radius_km = models.DecimalField(max_digits=5, decimal_places=2, default=2)
    capacity_mbps = models.PositiveIntegerField(default=200)
    current_load_mbps = models.PositiveIntegerField(default=0)
    power_source = models.CharField(max_length=20, default="grid")  # grid, solar, battery
    battery_percent = models.PositiveIntegerField(null=True, blank=True)
    starlink_stats = models.JSONField(default=dict, blank=True)  # latency_ms, obstruction_pct, downlink_mbps...
    last_seen = models.DateTimeField(null=True, blank=True)
    is_public = models.BooleanField(default=True)  # shown on the status page
    heartbeat_token = models.CharField(max_length=40, default=_token, unique=True)
    # Generated router secrets (WireGuard key pair, SNMP community, backup password). Admin-only; never shown publicly.
    router_secrets = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return self.name

    @property
    def load_percent(self):
        return round(100 * self.current_load_mbps / self.capacity_mbps) if self.capacity_mbps else 0


class Incident(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Ongoing"
        MONITORING = "monitoring", "Fixed, monitoring"
        RESOLVED = "resolved", "Resolved"

    title = models.CharField(max_length=120)
    public_note = models.TextField(blank=True)
    severity = models.CharField(max_length=10, default="major")  # minor, major, critical
    sites = models.ManyToManyField(Site, related_name="incidents")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN, db_index=True)
    auto_detected = models.BooleanField(default=False)
    started_at = models.DateTimeField()
    resolved_at = models.DateTimeField(null=True, blank=True)
    credited_hours = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-started_at"]


class UsageRecord(models.Model):
    customer = models.ForeignKey("customers.Customer", on_delete=models.CASCADE, related_name="usage")
    date = models.DateField()
    download_mb = models.PositiveBigIntegerField(default=0)
    upload_mb = models.PositiveBigIntegerField(default=0)
    peak_hour = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["date"]
        constraints = [models.UniqueConstraint(fields=["customer", "date"], name="uniq_usage_day")]


class RadiusAction(models.Model):
    """Every instruction sent to RADIUS/MikroTik, kept for audit and retries."""

    at = models.DateTimeField(auto_now_add=True)
    username = models.CharField(max_length=64, db_index=True)
    action = models.CharField(max_length=20)  # upsert, disable, coa, disconnect
    payload = models.JSONField(default=dict)
    ok = models.BooleanField(default=True)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-at"]


class SiteMetric(models.Model):
    """One heartbeat sample per site per minute: powers traffic charts and alerts."""

    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="metrics")
    at = models.DateTimeField(db_index=True)
    load_mbps = models.FloatField(default=0)
    latency_ms = models.FloatField(null=True, blank=True)
    loss_pct = models.FloatField(null=True, blank=True)
    online = models.BooleanField(default=True)

    class Meta:
        ordering = ["at"]


class LiveSession(models.Model):
    """Who is online right now and how fast they're going (from RADIUS accounting, refreshed every minute)."""

    username = models.CharField(max_length=64, unique=True)
    kind = models.CharField(max_length=10, default="pppoe")  # pppoe, hotspot
    customer = models.ForeignKey("customers.Customer", null=True, blank=True, on_delete=models.SET_NULL)
    site = models.ForeignKey(Site, null=True, blank=True, on_delete=models.SET_NULL)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    mac_address = models.CharField(max_length=17, blank=True)
    started_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    bytes_down = models.PositiveBigIntegerField(default=0)
    bytes_up = models.PositiveBigIntegerField(default=0)
    rate_down_kbps = models.PositiveIntegerField(default=0)
    rate_up_kbps = models.PositiveIntegerField(default=0)
    plan_down_mbps = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-rate_down_kbps"]


class CoverageRequest(models.Model):
    """'Bring Zynet here': people outside coverage register demand, so you build where customers are waiting."""

    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=15)
    area = models.CharField(max_length=120, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    wants = models.CharField(max_length=10, default="home")  # home, business, hotspot
    created_at = models.DateTimeField(auto_now_add=True)
    contacted = models.BooleanField(default=False)


class CustomerLink(models.Model):
    """Health of one home customer's connection (their outdoor unit and router), worked out every few minutes."""

    class Status(models.TextChoices):
        ONLINE = "online", "Working"
        UNSTABLE = "unstable", "Keeps reconnecting"
        WEAK = "weak", "Weak signal"
        OFFLINE = "offline", "Offline"
        TOWER_DOWN = "tower_down", "Tower offline"
        NEVER = "never", "Never connected"

    customer = models.OneToOneField("customers.Customer", on_delete=models.CASCADE, related_name="link")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NEVER, db_index=True)
    status_since = models.DateTimeField(null=True, blank=True)
    last_seen = models.DateTimeField(null=True, blank=True)
    session_start = models.DateTimeField(null=True, blank=True)
    reconnects = models.JSONField(default=list, blank=True)  # timestamps of new sessions in the last 24 hours
    signal_dbm = models.IntegerField(null=True, blank=True)
    ccq_percent = models.PositiveIntegerField(null=True, blank=True)
    signal_at = models.DateTimeField(null=True, blank=True)
    cpe_mac = models.CharField(max_length=17, blank=True)
    customer_told = models.BooleanField(default=False)
    job_opened = models.ForeignKey("operations.InstallationJob", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["status", "-status_since"]

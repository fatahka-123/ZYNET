from django.db import models


class Plan(models.Model):
    class Duration(models.TextChoices):
        HOUR = "hour", "Hourly"
        DAY = "day", "Daily"
        WEEK = "week", "Weekly"
        MONTH = "month", "Monthly"

    DURATION_HOURS = {"hour": 1, "day": 24, "week": 24 * 7, "month": 24 * 30}

    name = models.CharField(max_length=60)
    code = models.SlugField(max_length=40, unique=True)
    download_mbps = models.PositiveIntegerField()
    upload_mbps = models.PositiveIntegerField()
    duration = models.CharField(max_length=10, choices=Duration.choices, default=Duration.MONTH)
    duration_count = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    data_cap_mb = models.PositiveIntegerField(null=True, blank=True)  # None = unlimited
    is_hotspot = models.BooleanField(default=False)
    is_business = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["is_hotspot", "sort_order", "price"]

    def __str__(self):
        return f"{self.name} ({self.download_mbps} Mbps, KSh {self.price})"

    @property
    def hours(self):
        return self.DURATION_HOURS[self.duration] * self.duration_count

    @property
    def rate_limit(self):
        """MikroTik rate limit: upload/download."""
        return f"{self.upload_mbps}M/{self.download_mbps}M"

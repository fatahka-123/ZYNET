from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """A person who can sign in. Customers and staff share this model; the role decides access."""

    class Role(models.TextChoices):
        CUSTOMER = "customer", "Customer"
        OWNER = "owner", "Owner"
        ADMIN = "admin", "Administrator"
        SUPPORT = "support", "Support agent"
        FINANCE = "finance", "Finance"
        TECHNICIAN = "technician", "Field technician"
        AGENT = "agent", "Sales agent"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    phone = models.CharField(max_length=15, unique=True, null=True, blank=True)

    @property
    def is_staff_member(self):
        return self.role != self.Role.CUSTOMER

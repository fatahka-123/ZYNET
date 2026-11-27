from decimal import Decimal

from django.conf import settings
from django.db import models, transaction


class Agent(models.Model):
    """
    A shop or reseller. Agents pre-load float with Zynet; each cash sale uses float minus their commission,
    so Zynet is always paid up front and commissions are earned instantly.
    """

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="agent")
    business_name = models.CharField(max_length=120)
    location = models.CharField(max_length=120, blank=True)
    commission_percent = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("5"))
    float_balance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    commission_earned = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.business_name

    @transaction.atomic
    def charge(self, sale_amount, kind, reference=""):
        agent = Agent.objects.select_for_update().get(pk=self.pk)
        commission = (Decimal(sale_amount) * agent.commission_percent / 100).quantize(Decimal("0.01"))
        cost = Decimal(sale_amount) - commission
        if agent.float_balance < cost:
            raise ValueError(f"Not enough float. Needed KSh {cost:,.0f}, available KSh {agent.float_balance:,.0f}.")
        agent.float_balance -= cost
        agent.commission_earned += commission
        agent.save(update_fields=["float_balance", "commission_earned"])
        self.float_balance, self.commission_earned = agent.float_balance, agent.commission_earned
        return AgentSale.objects.create(agent=agent, kind=kind, amount=sale_amount, commission=commission, reference=reference)


class AgentSale(models.Model):
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT, related_name="sales")
    kind = models.CharField(max_length=20)  # voucher, renewal, registration, float_topup
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    commission = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    reference = models.CharField(max_length=80, blank=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-at"]

from django.db import models

from apps.customers.models import Customer


class Conversation(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="conversations")
    channel = models.CharField(max_length=12, default="app")  # app, whatsapp
    started_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10)  # user, assistant
    content = models.TextField(max_length=4000)
    actions = models.JSONField(default=list, blank=True)  # buttons the app shows (customer confirms)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["at"]

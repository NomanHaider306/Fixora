from django.db import models
from django.conf import settings
from providers.models import ProviderProfile
from bookings.models import Booking


class Notification(models.Model):
    class Type(models.TextChoices):
        BOOKING = 'booking', 'Booking Update'
        MESSAGE = 'message', 'New Message'
        PAYMENT = 'payment', 'Payment & Receipt'
        REVIEW = 'review', 'Review & Rating'
        SYSTEM = 'system', 'Platform Notice'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications'
    )
    title = models.CharField(max_length=160)
    message = models.TextField()
    notification_type = models.CharField(max_length=20, choices=Type.choices, default=Type.BOOKING)
    link = models.CharField(max_length=255, blank=True, default='')
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.get_notification_type_display()}] {self.title} -> {self.user.email}"


class Conversation(models.Model):
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='customer_conversations'
    )
    provider = models.ForeignKey(
        ProviderProfile,
        on_delete=models.CASCADE,
        related_name='provider_conversations'
    )
    booking = models.ForeignKey(
        Booking,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='conversations'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('customer', 'provider')
        ordering = ['-updated_at']

    def __str__(self):
        return f"Chat: {self.customer.get_full_name() or self.customer.email} <-> {self.provider.display_name}"


class ChatMessage(models.Model):
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name='messages'
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sent_messages'
    )
    content = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Msg #{self.id} from {self.sender.email}"


class Announcement(models.Model):
    class Audience(models.TextChoices):
        ALL = 'all', 'All Users'
        CUSTOMERS = 'customers', 'Customers Only'
        PROVIDERS = 'providers', 'Service Providers Only'

    class Level(models.TextChoices):
        INFO = 'info', 'Information'
        SUCCESS = 'success', 'Good News / Update'
        WARNING = 'warning', 'Important Notice'

    title = models.CharField(max_length=180)
    content = models.TextField()
    audience = models.CharField(max_length=20, choices=Audience.choices, default=Audience.ALL)
    level = models.CharField(max_length=20, choices=Level.choices, default=Level.INFO)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='announcements_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.get_audience_display()})"

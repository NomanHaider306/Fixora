import uuid
from decimal import Decimal
from django.db import models
from django.conf import settings
from providers.models import ProviderProfile
from services.models import ServiceCategory
from estimates.models import EstimateRequest


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending Approval'
        ACCEPTED = 'accepted', 'Accepted'
        RESCHEDULED = 'rescheduled', 'Rescheduled'
        IN_PROGRESS = 'in_progress', 'In Progress'
        COMPLETED = 'completed', 'Completed'
        REJECTED = 'rejected', 'Rejected'
        CANCELLED = 'cancelled', 'Cancelled'

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='bookings'
    )
    provider = models.ForeignKey(
        ProviderProfile,
        on_delete=models.CASCADE,
        related_name='provider_bookings'
    )
    service_category = models.ForeignKey(
        ServiceCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bookings'
    )
    estimate_request = models.OneToOneField(
        EstimateRequest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='booking'
    )
    title = models.CharField(max_length=200, verbose_name="Service Title")
    description = models.TextField(verbose_name="Job Description")
    service_address = models.CharField(max_length=255, verbose_name="Service Address")
    city = models.CharField(max_length=100, default='Lahore', verbose_name="City")
    scheduled_date = models.DateField(verbose_name="Scheduled Date")
    scheduled_time = models.TimeField(verbose_name="Scheduled Time")
    agreed_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        verbose_name="Service Fee (PKR)"
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )
    provider_notes = models.TextField(blank=True, default='', verbose_name="Provider Notes")
    cancellation_reason = models.CharField(max_length=255, blank=True, default='')
    reschedule_note = models.CharField(max_length=255, blank=True, default='')
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Booking'
        verbose_name_plural = 'Bookings'

    def __str__(self):
        return f"Booking #{self.id}: {self.title} ({self.get_status_display()})"

    @property
    def can_cancel(self):
        return self.status in [self.Status.PENDING, self.Status.ACCEPTED, self.Status.RESCHEDULED]

    @property
    def can_reschedule(self):
        return self.status in [self.Status.PENDING, self.Status.ACCEPTED, self.Status.RESCHEDULED]

    @property
    def can_review(self):
        return self.status == self.Status.COMPLETED and not hasattr(self, 'review')


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = 'cash', 'Cash on Completion'
        JAZZCASH = 'jazzcash', 'JazzCash Mobile Wallet'
        EASYPAISA = 'easypaisa', 'Easypaisa Mobile Wallet'
        ONLINE_CARD = 'online_card', 'Debit / Credit Card'
        BANK_TRANSFER = 'bank_transfer', 'Bank Transfer (IBFT)'

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending Payment'
        PAID = 'paid', 'Paid'
        REFUNDED = 'refunded', 'Refunded'

    booking = models.OneToOneField(
        Booking,
        on_delete=models.CASCADE,
        related_name='payment'
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='payments'
    )
    provider = models.ForeignKey(
        ProviderProfile,
        on_delete=models.CASCADE,
        related_name='earnings'
    )
    method = models.CharField(
        max_length=20,
        choices=Method.choices,
        default=Method.CASH
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Total Amount (PKR)")
    platform_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    provider_earnings = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    transaction_id = models.CharField(max_length=40, unique=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Payment'
        verbose_name_plural = 'Payments'

    def save(self, *args, **kwargs):
        if not self.transaction_id:
            self.transaction_id = f"FXR-{uuid.uuid4().hex[:10].upper()}"
        if self.amount is not None:
            fee_rate = Decimal('0.05')
            self.platform_fee = (self.amount * fee_rate).quantize(Decimal('0.01'))
            self.provider_earnings = (self.amount - self.platform_fee).quantize(Decimal('0.01'))
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Receipt {self.transaction_id} - PKR {self.amount} ({self.get_status_display()})"

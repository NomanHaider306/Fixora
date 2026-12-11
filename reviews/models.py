from decimal import Decimal
from django.db import models
from django.db.models import Avg, Count
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from providers.models import ProviderProfile
from bookings.models import Booking


class Review(models.Model):
    booking = models.OneToOneField(
        Booking,
        on_delete=models.CASCADE,
        related_name='review'
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reviews_written'
    )
    provider = models.ForeignKey(
        ProviderProfile,
        on_delete=models.CASCADE,
        related_name='reviews'
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        verbose_name="Rating (1 to 5 Stars)"
    )
    comment = models.TextField(verbose_name="Review Comment")
    provider_reply = models.TextField(blank=True, default='', verbose_name="Provider Reply")
    replied_at = models.DateTimeField(null=True, blank=True)
    is_flagged = models.BooleanField(default=False, verbose_name="Flagged for Moderation")
    flag_reason = models.CharField(max_length=255, blank=True, default='')
    is_removed = models.BooleanField(default=False, verbose_name="Removed by Admin")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Review'
        verbose_name_plural = 'Reviews'

    def __str__(self):
        return f"{self.rating}★ by {self.customer.get_full_name() or self.customer.email} for {self.provider.display_name}"


def recalculate_provider_rating(provider):
    """Recalculate average rating and review count from non-removed reviews (US27)."""
    stats = provider.reviews.filter(is_removed=False).aggregate(
        avg=Avg('rating'),
        cnt=Count('id')
    )
    cnt = stats['cnt'] or 0
    avg = stats['avg']
    provider.review_count = cnt
    provider.rating = Decimal(str(round(avg, 2))) if avg is not None else Decimal('5.00')
    provider.save(update_fields=['rating', 'review_count'])

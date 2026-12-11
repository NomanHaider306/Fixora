from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from django.urls import reverse

from .models import Review, recalculate_provider_rating
from .forms import ReviewCreateForm, ProviderReplyForm, ReviewFlagForm
from bookings.models import Booking


@login_required
def review_create(request, booking_id):
    """US25 - Customer submits rating & review for a completed booking."""
    booking = get_object_or_404(Booking.objects.select_related('provider', 'customer'), pk=booking_id)
    if booking.customer != request.user and not request.user.is_administrator:
        raise PermissionDenied("Only the customer who booked this job can leave a review.")

    if booking.status != Booking.Status.COMPLETED:
        messages.error(request, "You can only review a job after it is marked Completed.")
        return redirect('bookings:detail', pk=booking.pk)

    if hasattr(booking, 'review'):
        messages.info(request, "You have already submitted a review for this booking.")
        return redirect('bookings:detail', pk=booking.pk)

    if request.method == 'POST':
        form = ReviewCreateForm(request.POST)
        if form.is_valid():
            rev = form.save(commit=False)
            rev.booking = booking
            rev.customer = request.user
            rev.provider = booking.provider
            rev.save()
            recalculate_provider_rating(booking.provider)
            try:
                from communications.utils import create_notification
                create_notification(
                    booking.provider.user,
                    "New Customer Review",
                    f"{request.user.get_full_name() or request.user.email} rated you {rev.rating}★ on '{booking.title}'.",
                    notification_type='review',
                    link=reverse('providers:public_profile', args=[booking.provider.pk]),
                )
            except Exception:
                pass
            messages.success(request, "Thank you! Your review has been published.")
            return redirect('providers:public_profile', pk=booking.provider.pk)
    else:
        form = ReviewCreateForm()

    return render(request, 'reviews/review_create.html', {
        'booking': booking,
        'form': form,
    })


@login_required
def review_reply(request, pk):
    """US26 - Provider replies to a review on their profile."""
    review = get_object_or_404(Review.objects.select_related('provider', 'customer'), pk=pk)
    if not (hasattr(request.user, 'provider_profile') and review.provider == request.user.provider_profile):
        raise PermissionDenied("Only the reviewed provider can reply.")

    if request.method == 'POST':
        form = ProviderReplyForm(request.POST)
        if form.is_valid():
            review.provider_reply = form.cleaned_data['provider_reply']
            review.replied_at = timezone.now()
            review.save()
            try:
                from communications.utils import create_notification
                create_notification(
                    review.customer,
                    "Provider Replied to Your Review",
                    f"{review.provider.display_name} replied to your {review.rating}★ review.",
                    notification_type='review',
                    link=reverse('providers:public_profile', args=[review.provider.pk]),
                )
            except Exception:
                pass
            messages.success(request, "Your reply has been posted.")
        else:
            messages.error(request, "Reply cannot be empty.")
    return redirect('providers:public_profile', pk=review.provider.pk)


@login_required
def review_flag(request, pk):
    """US28 - Flag an inappropriate review for administrator moderation."""
    review = get_object_or_404(Review.objects.select_related('provider', 'customer'), pk=pk)

    if request.method == 'POST':
        form = ReviewFlagForm(request.POST)
        if form.is_valid():
            reason = form.cleaned_data['flag_reason']
            review.is_flagged = True
            review.flag_reason = reason
            review.save()
            try:
                from moderation.models import Report
                Report.objects.create(
                    reporter=request.user,
                    report_type=Report.ReportType.REVIEW,
                    reported_review=review,
                    reported_provider=review.provider,
                    subject=f"Flagged Review #{review.id} ({review.rating}★)",
                    description=reason,
                )
            except Exception:
                pass
            messages.warning(request, "Review has been flagged for administrator review.")
        else:
            messages.error(request, "Please specify a reason for flagging this review.")
    return redirect('providers:public_profile', pk=review.provider.pk)

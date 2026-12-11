from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Sum, Count, Q
from django.utils import timezone
from django.urls import reverse

from .models import Booking, Payment
from .forms import (
    BookingCreateForm,
    BookingRescheduleForm,
    BookingCancelForm,
    PaymentMethodForm,
)
from providers.models import ProviderProfile
from estimates.models import EstimateRequest
from availability.models import WeeklySchedule, BlockedDate


def _notify(user, title, message, notification_type='booking', link=''):
    try:
        from communications.utils import create_notification
        create_notification(user, title, message, notification_type=notification_type, link=link)
    except Exception:
        pass


def _is_provider_available_on(provider, target_date, target_time=None):
    """Check online status, blocked dates, and weekly schedule."""
    if not provider.is_online:
        return False, "This service provider is currently offline and not accepting new bookings."
    if BlockedDate.objects.filter(provider=provider, date=target_date).exists():
        return False, f"The provider has blocked {target_date.strftime('%b %d, %Y')}."
    day_of_week = target_date.weekday()
    sched = WeeklySchedule.objects.filter(provider=provider, day_of_week=day_of_week).first()
    if sched and not sched.is_working:
        return False, f"The provider does not work on {target_date.strftime('%A')}s."
    if sched and sched.is_working and target_time:
        if target_time < sched.start_time or target_time > sched.end_time:
            return False, (
                f"Selected time is outside the provider's working hours "
                f"({sched.start_time.strftime('%I:%M %p')} - {sched.end_time.strftime('%I:%M %p')})."
            )
    return True, ""


@login_required
def booking_create(request, provider_id):
    """US18 - Customer creates a new booking request with description & address."""
    if not request.user.is_customer and not request.user.is_administrator:
        messages.error(request, "Only customers can book services.")
        return redirect('accounts:dashboard_redirect')

    provider = get_object_or_404(ProviderProfile, pk=provider_id)
    if getattr(provider.user, 'is_banned', False):
        messages.error(request, "This provider account is currently suspended.")
        return redirect('discovery:search')

    if request.method == 'POST':
        form = BookingCreateForm(request.POST, provider=provider)
        if form.is_valid():
            sched_date = form.cleaned_data['scheduled_date']
            sched_time = form.cleaned_data['scheduled_time']
            ok, err_msg = _is_provider_available_on(provider, sched_date, sched_time)
            if not ok:
                messages.error(request, err_msg)
            else:
                booking = form.save(commit=False)
                booking.customer = request.user
                booking.provider = provider
                booking.agreed_price = provider.starting_price or provider.hourly_rate or Decimal('1000.00')
                booking.save()
                _notify(
                    provider.user,
                    "New Booking Request",
                    f"{request.user.get_full_name() or request.user.email} requested '{booking.title}' for {booking.scheduled_date}.",
                    notification_type='booking',
                    link=reverse('bookings:detail', args=[booking.pk]),
                )
                messages.success(request, f"Booking request #{booking.id} sent to {provider.display_name}!")
                return redirect('bookings:detail', pk=booking.pk)
        else:
            messages.error(request, "Please check the booking details below.")
    else:
        initial = {}
        if hasattr(request.user, 'customer_profile'):
            cp = request.user.customer_profile
            if cp.address:
                initial['service_address'] = cp.address
            if cp.city:
                initial['city'] = cp.city
        form = BookingCreateForm(provider=provider, initial=initial)

    return render(request, 'bookings/booking_create.html', {
        'form': form,
        'provider': provider,
    })


@login_required
def booking_from_estimate(request, estimate_id):
    """Convert an EstimateRequest (with a quote) into an active Booking."""
    estimate = get_object_or_404(EstimateRequest.objects.select_related('provider', 'service_category'), pk=estimate_id)
    if estimate.customer != request.user and not request.user.is_administrator:
        raise PermissionDenied("You cannot book from another user's estimate.")

    if hasattr(estimate, 'booking'):
        return redirect('bookings:detail', pk=estimate.booking.pk)

    provider = estimate.provider
    quoted_price = estimate.response.estimated_price if hasattr(estimate, 'response') else (provider.starting_price or Decimal('1000.00'))

    if request.method == 'POST':
        form = BookingCreateForm(request.POST, provider=provider)
        if form.is_valid():
            sched_date = form.cleaned_data['scheduled_date']
            sched_time = form.cleaned_data['scheduled_time']
            ok, err_msg = _is_provider_available_on(provider, sched_date, sched_time)
            if not ok:
                messages.error(request, err_msg)
            else:
                booking = form.save(commit=False)
                booking.customer = request.user
                booking.provider = provider
                booking.estimate_request = estimate
                booking.agreed_price = quoted_price
                booking.save()
                _notify(
                    provider.user,
                    "New Booking from Estimate",
                    f"{request.user.get_full_name() or request.user.email} booked '{booking.title}' (PKR {quoted_price}).",
                    notification_type='booking',
                    link=reverse('bookings:detail', args=[booking.pk]),
                )
                messages.success(request, f"Booking #{booking.id} created from your estimate!")
                return redirect('bookings:detail', pk=booking.pk)
    else:
        form = BookingCreateForm(
            provider=provider,
            initial={
                'service_category': estimate.service_category,
                'title': estimate.title,
                'description': estimate.description,
                'service_address': estimate.job_address,
                'city': provider.city or 'Lahore',
                'scheduled_date': estimate.preferred_date,
            }
        )

    return render(request, 'bookings/booking_create.html', {
        'form': form,
        'provider': provider,
        'estimate': estimate,
        'quoted_price': quoted_price,
    })


@login_required
def customer_bookings_list(request):
    """US23 - Customer views booking history and active jobs."""
    if not request.user.is_customer and not request.user.is_administrator:
        messages.error(request, "Access restricted to customers.")
        return redirect('accounts:dashboard_redirect')

    status_filter = request.GET.get('status', '').strip()
    bookings = Booking.objects.filter(customer=request.user).select_related(
        'provider', 'provider__user', 'service_category'
    )
    if status_filter in [c[0] for c in Booking.Status.choices]:
        bookings = bookings.filter(status=status_filter)

    return render(request, 'bookings/customer_list.html', {
        'bookings': bookings,
        'status_filter': status_filter,
        'status_choices': Booking.Status.choices,
    })


@login_required
def provider_bookings_list(request):
    """US19 & US23 - Provider views incoming and historical bookings."""
    if not request.user.is_provider and not request.user.is_administrator:
        messages.error(request, "Access restricted to service providers.")
        return redirect('accounts:dashboard_redirect')

    profile = get_object_or_404(ProviderProfile, user=request.user)
    status_filter = request.GET.get('status', '').strip()
    bookings = Booking.objects.filter(provider=profile).select_related(
        'customer', 'service_category'
    )
    if status_filter in [c[0] for c in Booking.Status.choices]:
        bookings = bookings.filter(status=status_filter)

    return render(request, 'bookings/provider_list.html', {
        'profile': profile,
        'bookings': bookings,
        'status_filter': status_filter,
        'status_choices': Booking.Status.choices,
    })


@login_required
def booking_detail(request, pk):
    """US18-US23 - Full booking lifecycle view with actions, payment, and review link."""
    booking = get_object_or_404(
        Booking.objects.select_related('customer', 'provider', 'provider__user', 'service_category'),
        pk=pk
    )
    is_customer = (booking.customer == request.user)
    is_provider = (hasattr(request.user, 'provider_profile') and booking.provider == request.user.provider_profile)

    if not (is_customer or is_provider or request.user.is_administrator):
        raise PermissionDenied("You do not have permission to view this booking.")

    payment = getattr(booking, 'payment', None)
    review = getattr(booking, 'review', None)
    if review and review.is_removed:
        review = None

    return render(request, 'bookings/detail.html', {
        'booking': booking,
        'is_customer': is_customer,
        'is_provider': is_provider,
        'payment': payment,
        'review': review,
        'payment_form': PaymentMethodForm(instance=payment),
        'cancel_form': BookingCancelForm(),
    })


@login_required
def booking_accept(request, pk):
    """US19 - Provider accepts a pending/rescheduled booking."""
    booking = get_object_or_404(Booking, pk=pk)
    if not (hasattr(request.user, 'provider_profile') and booking.provider == request.user.provider_profile):
        raise PermissionDenied("Only the assigned provider can accept this booking.")

    if request.method == 'POST' and booking.status in [Booking.Status.PENDING, Booking.Status.RESCHEDULED]:
        agreed_price = request.POST.get('agreed_price')
        notes = request.POST.get('provider_notes', '').strip()
        if agreed_price:
            try:
                val = Decimal(agreed_price)
                if val > 0:
                    booking.agreed_price = val
            except Exception:
                pass
        if notes:
            booking.provider_notes = notes
        booking.status = Booking.Status.ACCEPTED
        booking.save()
        _notify(
            booking.customer,
            "Booking Accepted!",
            f"{booking.provider.display_name} accepted your booking '{booking.title}' for {booking.scheduled_date}.",
            notification_type='booking',
            link=reverse('bookings:detail', args=[booking.pk]),
        )
        messages.success(request, f"Booking #{booking.id} has been accepted.")
    return redirect('bookings:detail', pk=booking.pk)


@login_required
def booking_reject(request, pk):
    """US19 - Provider rejects a pending booking."""
    booking = get_object_or_404(Booking, pk=pk)
    if not (hasattr(request.user, 'provider_profile') and booking.provider == request.user.provider_profile):
        raise PermissionDenied("Only the assigned provider can reject this booking.")

    if request.method == 'POST' and booking.status in [Booking.Status.PENDING, Booking.Status.RESCHEDULED]:
        reason = request.POST.get('provider_notes', '').strip() or "Provider unavailable for the requested slot."
        booking.provider_notes = reason
        booking.status = Booking.Status.REJECTED
        booking.save()
        _notify(
            booking.customer,
            "Booking Declined",
            f"{booking.provider.display_name} could not accept '{booking.title}': {reason}",
            notification_type='booking',
            link=reverse('bookings:detail', args=[booking.pk]),
        )
        messages.info(request, f"Booking #{booking.id} was declined.")
    return redirect('bookings:detail', pk=booking.pk)


@login_required
def booking_start(request, pk):
    """US22 - Provider marks an accepted job as In Progress."""
    booking = get_object_or_404(Booking, pk=pk)
    if not (hasattr(request.user, 'provider_profile') and booking.provider == request.user.provider_profile):
        raise PermissionDenied("Only the assigned provider can start this job.")

    if request.method == 'POST' and booking.status in [Booking.Status.ACCEPTED, Booking.Status.RESCHEDULED]:
        booking.status = Booking.Status.IN_PROGRESS
        booking.save()
        _notify(
            booking.customer,
            "Job Started",
            f"{booking.provider.display_name} has started work on '{booking.title}'.",
            notification_type='booking',
            link=reverse('bookings:detail', args=[booking.pk]),
        )
        messages.success(request, f"Job #{booking.id} is now In Progress.")
    return redirect('bookings:detail', pk=booking.pk)


@login_required
def booking_complete(request, pk):
    """US22 - Mark job as Completed."""
    booking = get_object_or_404(Booking, pk=pk)
    is_provider = (hasattr(request.user, 'provider_profile') and booking.provider == request.user.provider_profile)
    is_customer = (booking.customer == request.user)
    if not (is_provider or is_customer or request.user.is_administrator):
        raise PermissionDenied("Unauthorized.")

    if request.method == 'POST' and booking.status in [Booking.Status.ACCEPTED, Booking.Status.RESCHEDULED, Booking.Status.IN_PROGRESS]:
        booking.status = Booking.Status.COMPLETED
        booking.completed_at = timezone.now()
        booking.save()
        # Ensure a pending Payment record exists if not already created
        Payment.objects.get_or_create(
            booking=booking,
            defaults={
                'customer': booking.customer,
                'provider': booking.provider,
                'amount': booking.agreed_price,
                'method': Payment.Method.CASH,
                'status': Payment.Status.PENDING,
            }
        )
        target_user = booking.customer if is_provider else booking.provider.user
        _notify(
            target_user,
            "Job Marked Complete",
            f"Booking '{booking.title}' has been marked completed. You can now proceed with payment & review.",
            notification_type='booking',
            link=reverse('bookings:detail', args=[booking.pk]),
        )
        messages.success(request, f"Booking #{booking.id} marked as Completed!")
    return redirect('bookings:detail', pk=booking.pk)


@login_required
def booking_reschedule(request, pk):
    """US20 - Customer or Provider reschedules a booking."""
    booking = get_object_or_404(Booking, pk=pk)
    is_customer = (booking.customer == request.user)
    is_provider = (hasattr(request.user, 'provider_profile') and booking.provider == request.user.provider_profile)
    if not (is_customer or is_provider or request.user.is_administrator):
        raise PermissionDenied("Unauthorized.")

    if not booking.can_reschedule:
        messages.error(request, "This booking cannot be rescheduled in its current status.")
        return redirect('bookings:detail', pk=booking.pk)

    if request.method == 'POST':
        form = BookingRescheduleForm(request.POST, instance=booking)
        if form.is_valid():
            sched_date = form.cleaned_data['scheduled_date']
            sched_time = form.cleaned_data['scheduled_time']
            ok, err_msg = _is_provider_available_on(booking.provider, sched_date, sched_time)
            if not ok:
                messages.error(request, err_msg)
            else:
                b = form.save(commit=False)
                b.status = Booking.Status.RESCHEDULED
                b.save()
                target_user = booking.provider.user if is_customer else booking.customer
                _notify(
                    target_user,
                    "Booking Rescheduled",
                    f"Booking '{b.title}' was rescheduled to {b.scheduled_date} at {b.scheduled_time.strftime('%I:%M %p')}.",
                    notification_type='booking',
                    link=reverse('bookings:detail', args=[b.pk]),
                )
                messages.success(request, "Booking rescheduled successfully!")
                return redirect('bookings:detail', pk=b.pk)
    else:
        form = BookingRescheduleForm(instance=booking)

    return render(request, 'bookings/reschedule.html', {
        'booking': booking,
        'form': form,
    })


@login_required
def booking_cancel(request, pk):
    """US21 - Customer or Provider cancels a booking."""
    booking = get_object_or_404(Booking, pk=pk)
    is_customer = (booking.customer == request.user)
    is_provider = (hasattr(request.user, 'provider_profile') and booking.provider == request.user.provider_profile)
    if not (is_customer or is_provider or request.user.is_administrator):
        raise PermissionDenied("Unauthorized.")

    if request.method == 'POST' and booking.can_cancel:
        form = BookingCancelForm(request.POST)
        if form.is_valid():
            booking.cancellation_reason = form.cleaned_data['cancellation_reason']
            booking.status = Booking.Status.CANCELLED
            booking.save()
            target_user = booking.provider.user if is_customer else booking.customer
            _notify(
                target_user,
                "Booking Cancelled",
                f"Booking '{booking.title}' was cancelled. Reason: {booking.cancellation_reason}",
                notification_type='booking',
                link=reverse('bookings:detail', args=[booking.pk]),
            )
            messages.info(request, f"Booking #{booking.id} has been cancelled.")
        else:
            messages.error(request, "Please provide a reason for cancellation.")
    return redirect('bookings:detail', pk=booking.pk)


@login_required
def booking_pay(request, pk):
    """US29 - Customer selects cash or online payment method and confirms payment."""
    booking = get_object_or_404(Booking, pk=pk)
    if booking.customer != request.user and not request.user.is_administrator:
        raise PermissionDenied("Only the customer for this booking can complete payment.")

    if booking.status not in [Booking.Status.ACCEPTED, Booking.Status.IN_PROGRESS, Booking.Status.COMPLETED]:
        messages.error(request, "Payment is only available once the booking is accepted or completed.")
        return redirect('bookings:detail', pk=booking.pk)

    payment, _ = Payment.objects.get_or_create(
        booking=booking,
        defaults={
            'customer': booking.customer,
            'provider': booking.provider,
            'amount': booking.agreed_price,
            'method': Payment.Method.CASH,
            'status': Payment.Status.PENDING,
        }
    )

    if request.method == 'POST':
        form = PaymentMethodForm(request.POST, instance=payment)
        if form.is_valid():
            p = form.save(commit=False)
            p.amount = booking.agreed_price
            p.status = Payment.Status.PAID
            p.paid_at = timezone.now()
            p.save()
            _notify(
                booking.provider.user,
                "Payment Received",
                f"Payment of PKR {p.amount} via {p.get_method_display()} recorded for '{booking.title}'.",
                notification_type='payment',
                link=reverse('bookings:receipt', args=[booking.pk]),
            )
            messages.success(request, f"Payment confirmed! Receipt ID: {p.transaction_id}")
            return redirect('bookings:receipt', pk=booking.pk)

    return redirect('bookings:detail', pk=booking.pk)


@login_required
def booking_receipt(request, pk):
    """US30 - Customer & Provider viewable/printable receipt."""
    booking = get_object_or_404(Booking.objects.select_related('customer', 'provider', 'service_category'), pk=pk)
    is_customer = (booking.customer == request.user)
    is_provider = (hasattr(request.user, 'provider_profile') and booking.provider == request.user.provider_profile)
    if not (is_customer or is_provider or request.user.is_administrator):
        raise PermissionDenied("Unauthorized.")

    payment = get_object_or_404(Payment, booking=booking)
    return render(request, 'bookings/receipt.html', {
        'booking': booking,
        'payment': payment,
    })


@login_required
def provider_earnings(request):
    """US31 - Provider earnings summary, cash vs online breakdown, and payout history."""
    if not request.user.is_provider and not request.user.is_administrator:
        messages.error(request, "Access restricted to service providers.")
        return redirect('accounts:dashboard_redirect')

    profile = get_object_or_404(ProviderProfile, user=request.user)
    payments = Payment.objects.filter(provider=profile).select_related('booking', 'customer')

    paid_qs = payments.filter(status=Payment.Status.PAID)
    pending_qs = payments.filter(status=Payment.Status.PENDING)

    total_gross = paid_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    total_net = paid_qs.aggregate(total=Sum('provider_earnings'))['total'] or Decimal('0.00')
    total_fees = paid_qs.aggregate(total=Sum('platform_fee'))['total'] or Decimal('0.00')
    pending_amount = pending_qs.aggregate(total=Sum('provider_earnings'))['total'] or Decimal('0.00')

    cash_total = paid_qs.filter(method=Payment.Method.CASH).aggregate(total=Sum('provider_earnings'))['total'] or Decimal('0.00')
    online_total = paid_qs.exclude(method=Payment.Method.CASH).aggregate(total=Sum('provider_earnings'))['total'] or Decimal('0.00')

    return render(request, 'bookings/provider_earnings.html', {
        'profile': profile,
        'payments': payments,
        'total_gross': total_gross,
        'total_net': total_net,
        'total_fees': total_fees,
        'pending_amount': pending_amount,
        'cash_total': cash_total,
        'online_total': online_total,
        'completed_jobs_count': paid_qs.count(),
    })

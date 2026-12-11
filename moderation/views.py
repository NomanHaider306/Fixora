from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Sum, Avg, Count, Q
from django.urls import reverse

from .models import Report, AdminAuditLog
from .forms import ComplaintCreateForm, ReportResolutionForm
from providers.models import ProviderProfile, IdentityDocument
from bookings.models import Booking, Payment
from reviews.models import Review, recalculate_provider_rating
from services.models import ServiceCategory
from communications.models import Announcement
from communications.forms import AnnouncementForm
from communications.utils import create_notification

User = get_user_model()


def _require_admin(request):
    if not request.user.is_administrator:
        raise PermissionDenied("Administrator privileges required.")


def _log_admin(user, action, target_type, target_id, details):
    AdminAuditLog.objects.create(
        admin_user=user,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        details=details,
    )


@login_required
def file_booking_complaint(request, booking_id):
    """US39 - Customer files a complaint/dispute on a booking."""
    booking = get_object_or_404(Booking.objects.select_related('provider', 'customer'), pk=booking_id)
    if booking.customer != request.user and not request.user.is_administrator:
        raise PermissionDenied("Only the booking customer can file a complaint.")

    if request.method == 'POST':
        form = ComplaintCreateForm(request.POST)
        if form.is_valid():
            rep = form.save(commit=False)
            rep.reporter = request.user
            rep.report_type = Report.ReportType.BOOKING_COMPLAINT
            rep.booking = booking
            rep.reported_provider = booking.provider
            rep.save()
            messages.success(request, f"Your complaint #{rep.id} has been submitted to Fixora Trust & Safety.")
            return redirect('moderation:my_reports')
    else:
        form = ComplaintCreateForm(initial={'subject': f"Issue with Booking #{booking.id}: {booking.title}"})

    return render(request, 'moderation/file_complaint.html', {
        'form': form,
        'booking': booking,
        'provider': booking.provider,
    })


@login_required
def report_provider(request, provider_id):
    """US37 - User reports a suspicious or scam provider profile."""
    provider = get_object_or_404(ProviderProfile, pk=provider_id)
    if request.method == 'POST':
        form = ComplaintCreateForm(request.POST)
        if form.is_valid():
            rep = form.save(commit=False)
            rep.reporter = request.user
            rep.report_type = Report.ReportType.PROVIDER
            rep.reported_provider = provider
            rep.save()
            messages.warning(request, f"Profile report #{rep.id} submitted for administrator review.")
            return redirect('providers:public_profile', pk=provider.pk)
    else:
        form = ComplaintCreateForm(initial={'subject': f"Report Provider: {provider.display_name}"})

    return render(request, 'moderation/file_complaint.html', {
        'form': form,
        'provider': provider,
    })


@login_required
def my_reports_list(request):
    """Customer/User views their filed complaints & dispute statuses."""
    reports = Report.objects.filter(reporter=request.user).select_related('reported_provider', 'booking')
    return render(request, 'moderation/my_reports.html', {'reports': reports})


@login_required
def admin_verifications(request):
    """US35 - Admin reviews provider identity verification requests."""
    _require_admin(request)
    status_filter = request.GET.get('status', 'submitted')
    docs = IdentityDocument.objects.select_related('provider', 'provider__user')
    if status_filter in ['submitted', 'verified', 'rejected']:
        docs = docs.filter(status=status_filter)

    return render(request, 'moderation/admin_verifications.html', {
        'documents': docs,
        'status_filter': status_filter,
    })


@login_required
def admin_verify_decision(request, doc_id, decision):
    """US35 - Approve or reject an IdentityDocument and update ProviderProfile.is_verified."""
    _require_admin(request)
    doc = get_object_or_404(IdentityDocument.objects.select_related('provider', 'provider__user'), pk=doc_id)

    if request.method == 'POST' and decision in ['approve', 'reject']:
        if decision == 'approve':
            doc.status = IdentityDocument.Status.VERIFIED
            doc.save(update_fields=['status'])
            doc.provider.is_verified = True
            doc.provider.save(update_fields=['is_verified'])
            _log_admin(
                request.user,
                'APPROVE_VERIFICATION',
                'IdentityDocument',
                doc.id,
                f"Approved {doc.get_document_type_display()} for {doc.provider.display_name}. Provider marked Verified."
            )
            create_notification(
                doc.provider.user,
                "Identity Verified!",
                "Congratulations! Your identity document has been approved and your profile now displays the Verified badge.",
                notification_type='system',
                link=reverse('providers:public_profile', args=[doc.provider.pk]),
            )
            messages.success(request, f"{doc.provider.display_name} is now Verified!")
        else:
            doc.status = IdentityDocument.Status.REJECTED
            doc.save(update_fields=['status'])
            _log_admin(
                request.user,
                'REJECT_VERIFICATION',
                'IdentityDocument',
                doc.id,
                f"Rejected {doc.get_document_type_display()} for {doc.provider.display_name}."
            )
            create_notification(
                doc.provider.user,
                "Verification Document Rejected",
                "Your submitted identity document could not be verified. Please upload a clearer document.",
                notification_type='system',
                link=reverse('providers:document_submission'),
            )
            messages.warning(request, f"Document #{doc.id} rejected.")
    return redirect('moderation:admin_verifications')


@login_required
def admin_reports_list(request):
    """US37 - Admin views reported profiles, flagged reviews, and customer complaints."""
    _require_admin(request)
    status_filter = request.GET.get('status', '')
    type_filter = request.GET.get('type', '')

    reports = Report.objects.select_related(
        'reporter', 'reported_provider', 'reported_review', 'booking'
    )
    if status_filter:
        reports = reports.filter(status=status_filter)
    if type_filter:
        reports = reports.filter(report_type=type_filter)

    flagged_reviews = Review.objects.filter(is_flagged=True, is_removed=False).select_related('provider', 'customer')

    return render(request, 'moderation/admin_reports.html', {
        'reports': reports,
        'flagged_reviews': flagged_reviews,
        'status_filter': status_filter,
        'type_filter': type_filter,
    })


@login_required
def admin_report_detail(request, pk):
    """US40 - Admin resolves a complaint or dispute."""
    _require_admin(request)
    report = get_object_or_404(
        Report.objects.select_related('reporter', 'reported_provider', 'reported_provider__user', 'reported_review', 'booking'),
        pk=pk
    )

    if request.method == 'POST':
        form = ReportResolutionForm(request.POST, instance=report)
        if form.is_valid():
            r = form.save(commit=False)
            r.resolved_by = request.user
            r.save()
            _log_admin(
                request.user,
                'RESOLVE_DISPUTE',
                'Report',
                r.id,
                f"Updated report '{r.subject}' to {r.get_status_display()}. Resolution: {r.admin_resolution[:120]}"
            )
            create_notification(
                r.reporter,
                f"Report #{r.id} Updated",
                f"Your report '{r.subject}' is now {r.get_status_display()}.",
                notification_type='system',
                link=reverse('moderation:my_reports'),
            )
            messages.success(request, f"Report #{r.id} updated to {r.get_status_display()}.")
            return redirect('moderation:admin_reports')
    else:
        form = ReportResolutionForm(instance=report)

    return render(request, 'moderation/admin_report_detail.html', {
        'report': report,
        'form': form,
    })


@login_required
def admin_remove_review(request, review_id):
    """US38 - Admin removes an abusive or fraudulent review."""
    _require_admin(request)
    review = get_object_or_404(Review.objects.select_related('provider', 'customer'), pk=review_id)
    if request.method == 'POST':
        review.is_removed = True
        review.save(update_fields=['is_removed'])
        recalculate_provider_rating(review.provider)
        Report.objects.filter(reported_review=review, status__in=['open', 'investigating']).update(
            status=Report.Status.RESOLVED,
            admin_resolution="Abusive review removed by administrator.",
            resolved_by=request.user,
        )
        _log_admin(
            request.user,
            'REMOVE_REVIEW',
            'Review',
            review.id,
            f"Removed {review.rating}★ review by {review.customer.email} on {review.provider.display_name}."
        )
        messages.success(request, f"Review #{review.id} has been removed and provider rating recalculated.")
    return redirect('moderation:admin_reports')


@login_required
def admin_users_list(request):
    """US36 & US42 - Admin user account management & banning."""
    _require_admin(request)
    q = request.GET.get('q', '').strip()
    role = request.GET.get('role', '').strip()
    users = User.objects.all().order_by('-date_joined')
    if q:
        users = users.filter(
            Q(email__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q)
        )
    if role in [User.Role.CUSTOMER, User.Role.PROVIDER, User.Role.ADMIN]:
        users = users.filter(role=role)

    return render(request, 'moderation/admin_users.html', {
        'users': users,
        'q': q,
        'role_filter': role,
    })


@login_required
def admin_toggle_ban(request, user_id):
    """US36 - Ban or unban a user / scam profile."""
    _require_admin(request)
    target = get_object_or_404(User, pk=user_id)
    if target == request.user:
        messages.error(request, "You cannot ban your own administrator account.")
        return redirect('moderation:admin_users')

    if request.method == 'POST':
        if target.is_banned:
            target.is_banned = False
            target.ban_reason = ''
            target.is_active = True
            target.save(update_fields=['is_banned', 'ban_reason', 'is_active'])
            _log_admin(request.user, 'UNBAN_USER', 'User', target.id, f"Unbanned user {target.email}.")
            messages.success(request, f"Account {target.email} has been reinstated.")
        else:
            reason = request.POST.get('ban_reason', '').strip() or "Scam / policy violation detected by Trust & Safety."
            target.is_banned = True
            target.ban_reason = reason
            target.save(update_fields=['is_banned', 'ban_reason'])
            if hasattr(target, 'provider_profile'):
                target.provider_profile.is_online = False
                target.provider_profile.save(update_fields=['is_online'])
            _log_admin(request.user, 'BAN_USER', 'User', target.id, f"Banned {target.email}: {reason}")
            messages.warning(request, f"Account {target.email} has been banned.")
    return redirect('moderation:admin_users')


@login_required
def admin_announcements(request):
    """US34 - Admin creates and manages global announcements."""
    _require_admin(request)
    if request.method == 'POST':
        form = AnnouncementForm(request.POST)
        if form.is_valid():
            ann = form.save(commit=False)
            ann.created_by = request.user
            ann.save()
            _log_admin(request.user, 'CREATE_ANNOUNCEMENT', 'Announcement', ann.id, f"Published announcement: {ann.title}")
            messages.success(request, "Global announcement published!")
            return redirect('moderation:admin_announcements')
    else:
        form = AnnouncementForm()

    announcements = Announcement.objects.all()
    return render(request, 'moderation/admin_announcements.html', {
        'form': form,
        'announcements': announcements,
    })


@login_required
def admin_toggle_announcement(request, pk):
    _require_admin(request)
    ann = get_object_or_404(Announcement, pk=pk)
    if request.method == 'POST':
        ann.is_active = not ann.is_active
        ann.save(update_fields=['is_active'])
        _log_admin(request.user, 'TOGGLE_ANNOUNCEMENT', 'Announcement', ann.id, f"Set active={ann.is_active} for '{ann.title}'")
    return redirect('moderation:admin_announcements')


@login_required
def admin_analytics(request):
    """US43 - Platform statistics & analytics dashboard."""
    _require_admin(request)

    total_users = User.objects.count()
    total_customers = User.objects.filter(role=User.Role.CUSTOMER).count()
    total_providers = ProviderProfile.objects.count()
    verified_providers = ProviderProfile.objects.filter(is_verified=True).count()
    banned_users = User.objects.filter(is_banned=True).count()

    total_bookings = Booking.objects.count()
    completed_bookings = Booking.objects.filter(status=Booking.Status.COMPLETED).count()
    active_bookings = Booking.objects.filter(status__in=[Booking.Status.PENDING, Booking.Status.ACCEPTED, Booking.Status.IN_PROGRESS]).count()
    cancelled_bookings = Booking.objects.filter(status__in=[Booking.Status.CANCELLED, Booking.Status.REJECTED]).count()

    paid_payments = Payment.objects.filter(status=Payment.Status.PAID)
    total_gmv = paid_payments.aggregate(t=Sum('amount'))['t'] or Decimal('0.00')
    total_platform_fees = paid_payments.aggregate(t=Sum('platform_fee'))['t'] or Decimal('0.00')

    active_reviews = Review.objects.filter(is_removed=False)
    avg_rating = active_reviews.aggregate(a=Avg('rating'))['a']
    avg_rating = round(avg_rating, 2) if avg_rating is not None else 0

    open_reports = Report.objects.filter(status__in=[Report.Status.OPEN, Report.Status.INVESTIGATING]).count()
    pending_verifications = IdentityDocument.objects.filter(status=IdentityDocument.Status.SUBMITTED).count()

    top_categories = ServiceCategory.objects.annotate(
        pro_count=Count('providers'),
        booking_count=Count('bookings')
    ).order_by('-booking_count', '-pro_count')[:8]

    return render(request, 'moderation/admin_analytics.html', {
        'total_users': total_users,
        'total_customers': total_customers,
        'total_providers': total_providers,
        'verified_providers': verified_providers,
        'banned_users': banned_users,
        'total_bookings': total_bookings,
        'completed_bookings': completed_bookings,
        'active_bookings': active_bookings,
        'cancelled_bookings': cancelled_bookings,
        'total_gmv': total_gmv,
        'total_platform_fees': total_platform_fees,
        'total_reviews': active_reviews.count(),
        'avg_rating': avg_rating,
        'open_reports': open_reports,
        'pending_verifications': pending_verifications,
        'top_categories': top_categories,
    })


@login_required
def admin_audit_logs(request):
    """US44 - Administrative audit log."""
    _require_admin(request)
    logs = AdminAuditLog.objects.select_related('admin_user')[:150]
    return render(request, 'moderation/admin_audit_logs.html', {'logs': logs})

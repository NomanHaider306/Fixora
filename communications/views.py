from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.urls import reverse
from django.utils import timezone

from .models import Notification, Conversation, ChatMessage, Announcement
from .utils import create_notification
from providers.models import ProviderProfile


@login_required
def notifications_list(request):
    """US32 - Full notification center."""
    notifications = Notification.objects.filter(user=request.user)
    return render(request, 'communications/notifications.html', {
        'notifications': notifications,
    })


@login_required
def notification_mark_read(request, pk):
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.is_read = True
    notif.save(update_fields=['is_read'])
    if notif.link:
        return redirect(notif.link)
    return redirect('communications:notifications')


@login_required
def notifications_mark_all_read(request):
    if request.method == 'POST':
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        messages.success(request, "All notifications marked as read.")
    return redirect('communications:notifications')


@login_required
def notifications_api(request):
    """US32 - JSON endpoint for real-time notification polling."""
    unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
    items = []
    for n in Notification.objects.filter(user=request.user)[:6]:
        items.append({
            'id': n.id,
            'title': n.title,
            'message': n.message,
            'type': n.notification_type,
            'link': reverse('communications:notification_read', args=[n.pk]),
            'is_read': n.is_read,
            'created_at': n.created_at.strftime('%b %d, %I:%M %p'),
        })
    return JsonResponse({
        'unread_count': unread_count,
        'notifications': items,
    })


@login_required
def chat_inbox(request):
    """US33 - List all conversations for the logged-in customer or provider."""
    if request.user.is_provider and hasattr(request.user, 'provider_profile'):
        conversations = Conversation.objects.filter(
            provider=request.user.provider_profile
        ).select_related('customer', 'provider', 'booking')
    else:
        conversations = Conversation.objects.filter(
            customer=request.user
        ).select_related('customer', 'provider', 'provider__user', 'booking')

    conv_list = []
    for conv in conversations:
        last_msg = conv.messages.last()
        unread = conv.messages.filter(is_read=False).exclude(sender=request.user).count()
        conv_list.append({
            'conversation': conv,
            'last_message': last_msg,
            'unread_count': unread,
        })

    return render(request, 'communications/chat_inbox.html', {
        'conv_list': conv_list,
    })


@login_required
def chat_with_provider(request, provider_id):
    """US33 - Start or open an existing conversation with a service provider."""
    provider = get_object_or_404(ProviderProfile, pk=provider_id)
    if provider.user == request.user:
        messages.info(request, "You cannot chat with yourself.")
        return redirect('communications:chat_inbox')

    booking_id = request.GET.get('booking')
    booking = None
    if booking_id:
        from bookings.models import Booking
        booking = Booking.objects.filter(pk=booking_id, customer=request.user, provider=provider).first()

    conversation, created = Conversation.objects.get_or_create(
        customer=request.user,
        provider=provider,
        defaults={'booking': booking}
    )
    if booking and not conversation.booking:
        conversation.booking = booking
        conversation.save(update_fields=['booking'])

    return redirect('communications:chat_room', pk=conversation.pk)


@login_required
def chat_room(request, pk):
    """US33 - Real-time in-app chat room between customer and provider."""
    conversation = get_object_or_404(
        Conversation.objects.select_related('customer', 'provider', 'provider__user', 'booking'),
        pk=pk
    )
    is_customer = (conversation.customer == request.user)
    is_provider = (hasattr(request.user, 'provider_profile') and conversation.provider == request.user.provider_profile)

    if not (is_customer or is_provider or request.user.is_administrator):
        raise PermissionDenied("You are not a participant in this conversation.")

    # Mark incoming messages as read
    conversation.messages.filter(is_read=False).exclude(sender=request.user).update(is_read=True)

    if request.method == 'POST':
        content = request.POST.get('content', '').strip()
        if content:
            msg = ChatMessage.objects.create(
                conversation=conversation,
                sender=request.user,
                content=content
            )
            conversation.updated_at = timezone.now()
            conversation.save(update_fields=['updated_at'])

            recipient = conversation.provider.user if is_customer else conversation.customer
            create_notification(
                recipient,
                f"New Message from {request.user.get_full_name() or request.user.email}",
                content[:120],
                notification_type='message',
                link=reverse('communications:chat_room', args=[conversation.pk]),
            )
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'status': 'ok',
                    'message': {
                        'id': msg.id,
                        'sender_id': msg.sender_id,
                        'sender_name': msg.sender.get_full_name() or msg.sender.email,
                        'content': msg.content,
                        'created_at': msg.created_at.strftime('%I:%M %p'),
                        'is_mine': True,
                    }
                })
        return redirect('communications:chat_room', pk=conversation.pk)

    chat_messages = conversation.messages.select_related('sender')
    other_party_name = (
        conversation.provider.display_name if is_customer
        else (conversation.customer.get_full_name() or conversation.customer.email)
    )

    return render(request, 'communications/chat_room.html', {
        'conversation': conversation,
        'chat_messages': chat_messages,
        'is_customer': is_customer,
        'other_party_name': other_party_name,
    })


@login_required
def chat_messages_api(request, pk):
    """US33 - JSON polling endpoint for live in-app chat messages."""
    conversation = get_object_or_404(Conversation, pk=pk)
    is_customer = (conversation.customer == request.user)
    is_provider = (hasattr(request.user, 'provider_profile') and conversation.provider == request.user.provider_profile)
    if not (is_customer or is_provider or request.user.is_administrator):
        return JsonResponse({'error': 'Forbidden'}, status=403)

    after_id = request.GET.get('after', '0')
    try:
        after_id = int(after_id)
    except ValueError:
        after_id = 0

    conversation.messages.filter(is_read=False).exclude(sender=request.user).update(is_read=True)
    new_msgs = conversation.messages.filter(id__gt=after_id).select_related('sender')

    data = []
    for m in new_msgs:
        data.append({
            'id': m.id,
            'sender_id': m.sender_id,
            'sender_name': m.sender.get_full_name() or m.sender.email,
            'content': m.content,
            'created_at': m.created_at.strftime('%I:%M %p'),
            'is_mine': m.sender_id == request.user.id,
        })
    return JsonResponse({'messages': data})


def announcements_list(request):
    """US34 - View active global admin announcements."""
    announcements = Announcement.objects.filter(is_active=True)
    return render(request, 'communications/announcements.html', {
        'announcements': announcements,
    })

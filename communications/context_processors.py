from django.db.models import Q
from .models import Notification, ChatMessage, Announcement


def communications_context(request):
    """Injects unread notification/message counts and active global announcements."""
    ctx = {
        'unread_notifications_count': 0,
        'recent_notifications': [],
        'unread_messages_count': 0,
        'active_announcements': [],
    }
    try:
        if request.user.is_authenticated:
            ctx['unread_notifications_count'] = Notification.objects.filter(
                user=request.user, is_read=False
            ).count()
            ctx['recent_notifications'] = Notification.objects.filter(
                user=request.user
            )[:6]

            # Count unread messages where sender is the other party
            if request.user.is_provider and hasattr(request.user, 'provider_profile'):
                ctx['unread_messages_count'] = ChatMessage.objects.filter(
                    conversation__provider=request.user.provider_profile,
                    is_read=False
                ).exclude(sender=request.user).count()
            else:
                ctx['unread_messages_count'] = ChatMessage.objects.filter(
                    conversation__customer=request.user,
                    is_read=False
                ).exclude(sender=request.user).count()

            audiences = [Announcement.Audience.ALL]
            if request.user.is_customer:
                audiences.append(Announcement.Audience.CUSTOMERS)
            elif request.user.is_provider:
                audiences.append(Announcement.Audience.PROVIDERS)
            else:
                audiences.extend([Announcement.Audience.CUSTOMERS, Announcement.Audience.PROVIDERS])

            ctx['active_announcements'] = Announcement.objects.filter(
                is_active=True,
                audience__in=audiences
            )[:3]
        else:
            ctx['active_announcements'] = Announcement.objects.filter(
                is_active=True,
                audience=Announcement.Audience.ALL
            )[:2]
    except Exception:
        pass
    return ctx

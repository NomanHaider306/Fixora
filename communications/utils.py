from .models import Notification


def create_notification(user, title, message, notification_type='booking', link=''):
    """Create a real-time notification record for a user."""
    if user is None:
        return None
    return Notification.objects.create(
        user=user,
        title=title[:160],
        message=message,
        notification_type=notification_type,
        link=link[:255] if link else '',
    )

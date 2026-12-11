from django.urls import path
from . import views

app_name = 'communications'

urlpatterns = [
    # Notifications (US32)
    path('notifications/', views.notifications_list, name='notifications'),
    path('notifications/<int:pk>/read/', views.notification_mark_read, name='notification_read'),
    path('notifications/read-all/', views.notifications_mark_all_read, name='notifications_read_all'),
    path('api/notifications/', views.notifications_api, name='notifications_api'),

    # In-App Chat (US33)
    path('messages/', views.chat_inbox, name='chat_inbox'),
    path('messages/start/<int:provider_id>/', views.chat_with_provider, name='chat_start'),
    path('messages/<int:pk>/', views.chat_room, name='chat_room'),
    path('api/messages/<int:pk>/', views.chat_messages_api, name='chat_messages_api'),

    # Announcements (US34)
    path('announcements/', views.announcements_list, name='announcements'),
]

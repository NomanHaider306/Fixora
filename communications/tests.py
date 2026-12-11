from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from providers.models import ProviderProfile
from .models import Conversation, ChatMessage, Notification, Announcement

User = get_user_model()


class CommunicationsTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username='c1@fixora.pk', email='c1@fixora.pk', password='password123', role=User.Role.CUSTOMER
        )
        self.pro_user = User.objects.create_user(
            username='p1@fixora.pk', email='p1@fixora.pk', password='password123', role=User.Role.PROVIDER
        )
        self.provider = ProviderProfile.objects.create(user=self.pro_user, business_name='Pro Paint', city='Lahore')

    def test_chat_and_notifications_api(self):
        self.client.login(email='c1@fixora.pk', password='password123')
        resp = self.client.get(reverse('communications:chat_start', args=[self.provider.pk]))
        self.assertEqual(resp.status_code, 302)
        conv = Conversation.objects.get(customer=self.customer, provider=self.provider)

        self.client.post(reverse('communications:chat_room', args=[conv.pk]), {
            'content': 'Salam, are you available tomorrow?'
        })
        self.assertEqual(ChatMessage.objects.filter(conversation=conv).count(), 1)
        self.assertTrue(Notification.objects.filter(user=self.pro_user).exists())

        self.client.login(email='p1@fixora.pk', password='password123')
        api_resp = self.client.get(reverse('communications:notifications_api'))
        self.assertEqual(api_resp.status_code, 200)
        self.assertEqual(api_resp.json()['unread_count'], 1)

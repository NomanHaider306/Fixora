from datetime import date, time, timedelta
from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from providers.models import ProviderProfile
from bookings.models import Booking
from .models import Review

User = get_user_model()


class ReviewTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username='c@fixora.pk', email='c@fixora.pk', password='password123', role=User.Role.CUSTOMER
        )
        self.pro_user = User.objects.create_user(
            username='p@fixora.pk', email='p@fixora.pk', password='password123', role=User.Role.PROVIDER
        )
        self.provider = ProviderProfile.objects.create(user=self.pro_user, business_name='Pro Plumbing', city='Karachi')
        self.booking = Booking.objects.create(
            customer=self.customer,
            provider=self.provider,
            title='Fix Kitchen Sink',
            description='Leaking pipe',
            service_address='Clifton Block 2',
            city='Karachi',
            scheduled_date=date.today() + timedelta(days=1),
            scheduled_time=time(10, 0),
            agreed_price=Decimal('1200.00'),
            status=Booking.Status.COMPLETED,
        )

    def test_create_reply_and_flag_review(self):
        self.client.login(email='c@fixora.pk', password='password123')
        resp = self.client.post(reverse('reviews:create', args=[self.booking.pk]), {
            'rating': 4,
            'comment': 'Very punctual and neat work.',
        })
        self.assertEqual(resp.status_code, 302)
        self.provider.refresh_from_db()
        self.assertEqual(self.provider.review_count, 1)
        self.assertEqual(self.provider.rating, Decimal('4.00'))

        review = Review.objects.get(booking=self.booking)
        self.client.login(email='p@fixora.pk', password='password123')
        self.client.post(reverse('reviews:reply', args=[review.pk]), {
            'provider_reply': 'Thank you for choosing us!'
        })
        review.refresh_from_db()
        self.assertEqual(review.provider_reply, 'Thank you for choosing us!')

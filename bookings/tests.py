from datetime import date, time, timedelta
from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from providers.models import ProviderProfile
from services.models import ServiceCategory
from .models import Booking, Payment

User = get_user_model()


class BookingAndPaymentTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username='cust@fixora.pk',
            email='cust@fixora.pk',
            password='password123',
            role=User.Role.CUSTOMER,
            first_name='Ayesha',
            last_name='Khan'
        )
        self.pro_user = User.objects.create_user(
            username='pro@fixora.pk',
            email='pro@fixora.pk',
            password='password123',
            role=User.Role.PROVIDER,
            first_name='Usman',
            last_name='Ali'
        )
        self.provider = ProviderProfile.objects.create(
            user=self.pro_user,
            business_name='Usman Electricals',
            city='Lahore',
            starting_price=Decimal('1500.00'),
            is_online=True
        )
        self.category = ServiceCategory.objects.create(name='Electrical Services', slug='electrical')
        self.provider.categories.add(self.category)
        self.tomorrow = date.today() + timedelta(days=1)

    def test_full_booking_lifecycle_and_payment(self):
        self.client.login(email='cust@fixora.pk', password='password123')
        resp = self.client.post(reverse('bookings:create', args=[self.provider.pk]), {
            'service_category': self.category.pk,
            'title': 'Fix Main Breaker',
            'description': 'Breaker trips frequently when AC starts.',
            'service_address': 'House 12, DHA Phase 5',
            'city': 'Lahore',
            'scheduled_date': self.tomorrow.isoformat(),
            'scheduled_time': '11:00',
        })
        self.assertEqual(resp.status_code, 302)
        booking = Booking.objects.get(title='Fix Main Breaker')
        self.assertEqual(booking.status, Booking.Status.PENDING)

        # Provider accepts
        self.client.login(email='pro@fixora.pk', password='password123')
        resp = self.client.post(reverse('bookings:accept', args=[booking.pk]), {
            'agreed_price': '2000',
            'provider_notes': 'Will inspect wiring.',
        })
        self.assertEqual(resp.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.ACCEPTED)
        self.assertEqual(booking.agreed_price, Decimal('2000.00'))

        # Provider starts & completes job
        self.client.post(reverse('bookings:start', args=[booking.pk]))
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.IN_PROGRESS)

        self.client.post(reverse('bookings:complete', args=[booking.pk]))
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.COMPLETED)

        # Customer pays via JazzCash
        self.client.login(email='cust@fixora.pk', password='password123')
        resp = self.client.post(reverse('bookings:pay', args=[booking.pk]), {
            'method': Payment.Method.JAZZCASH,
        })
        self.assertEqual(resp.status_code, 302)
        payment = Payment.objects.get(booking=booking)
        self.assertEqual(payment.status, Payment.Status.PAID)
        self.assertEqual(payment.provider_earnings, Decimal('1900.00'))

        # Receipt loads
        resp = self.client.get(reverse('bookings:receipt', args=[booking.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, payment.transaction_id)

        # Provider earnings loads
        self.client.login(email='pro@fixora.pk', password='password123')
        resp = self.client.get(reverse('bookings:provider_earnings'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, '1900')

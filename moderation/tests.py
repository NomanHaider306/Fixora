from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from providers.models import ProviderProfile, IdentityDocument
from .models import AdminAuditLog, Report

User = get_user_model()


class ModerationTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='adm@fixora.pk', email='adm@fixora.pk', password='password123', role=User.Role.ADMIN, is_staff=True
        )
        self.pro_user = User.objects.create_user(
            username='p2@fixora.pk', email='p2@fixora.pk', password='password123', role=User.Role.PROVIDER
        )
        self.provider = ProviderProfile.objects.create(user=self.pro_user, business_name='Steel Works', city='Faisalabad')
        self.doc = IdentityDocument.objects.create(
            provider=self.provider,
            document_type=IdentityDocument.DocType.CNIC,
            document_file='id_documents/test.pdf'
        )

    def test_admin_verify_ban_and_analytics(self):
        self.client.login(email='adm@fixora.pk', password='password123')

        # Approve verification
        resp = self.client.post(reverse('moderation:admin_verify_decision', args=[self.doc.pk, 'approve']))
        self.assertEqual(resp.status_code, 302)
        self.provider.refresh_from_db()
        self.assertTrue(self.provider.is_verified)

        # Ban & unban provider
        self.client.post(reverse('moderation:admin_toggle_ban', args=[self.pro_user.pk]), {'ban_reason': 'Fraud'})
        self.pro_user.refresh_from_db()
        self.assertTrue(self.pro_user.is_banned)

        # Audit log recorded
        self.assertGreaterEqual(AdminAuditLog.objects.count(), 2)

        # Analytics page
        resp = self.client.get(reverse('moderation:admin_analytics'))
        self.assertEqual(resp.status_code, 200)

from django.test import TestCase
from django.urls import reverse
from django.core.files.base import ContentFile
from apps.accounts.models import User
from apps.courses.models import Course
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment


class ManualPaymentAdminTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(username='manual_admin', password='SafePass123', email='admin@example.test')
        self.student = User.objects.create_user(username='manual_student', password='SafePass123', role='student')
        self.course = Course.objects.create(title='Khóa test', description='Test', price=100000)
        self.enrollment = Enrollment.objects.create(student=self.student, course=self.course)
        self.payment = Payment.objects.create(student=self.student, course=self.course, enrollment=self.enrollment, amount=100000)
        self.url = reverse('admin:payments_payment_approve', args=[self.payment.pk])

    def test_cannot_approve_without_proof(self):
        self.client.force_login(self.admin)
        response = self.client.post(self.url, {'verified_bank': 'yes'})
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)

    def test_cannot_approve_without_bank_verification(self):
        self.payment.payment_proof.save('receipt.png', ContentFile(b'proof'), save=True)
        self.client.force_login(self.admin)
        self.client.post(self.url, {})
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)

    def test_approve_once_assigns_class(self):
        self.payment.payment_proof.save('receipt.png', ContentFile(b'proof'), save=True)
        self.client.force_login(self.admin)
        response = self.client.post(self.url, {'verified_bank': 'yes'})
        self.assertEqual(response.status_code, 302)
        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PAID)
        self.assertIsNotNone(self.enrollment.class_group_id)
        self.client.post(self.url, {'verified_bank': 'yes'})
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PAID)

    def test_student_cannot_approve(self):
        self.client.force_login(self.student)
        response = self.client.post(self.url, {'verified_bank': 'yes'})
        self.assertIn(response.status_code, (302, 403))
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)

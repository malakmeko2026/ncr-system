from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission

User = get_user_model()

class ReportsViewTest(TestCase):
    def test_redirect_when_anonymous(self):
        r = self.client.get(reverse('reports:list'))
        self.assertEqual(r.status_code, 302)

    def test_ok_when_logged_in(self):
        user = User.objects.create_user(username='repuser', password='pass123', is_staff=True)
        perms = Permission.objects.filter(codename__in=['view_ncr', 'add_ncr', 'change_ncr'])
        user.user_permissions.add(*perms)
        self.client.login(username='repuser', password='pass123')
        r = self.client.get(reverse('reports:list'))
        self.assertEqual(r.status_code, 200)

    def test_pdf_export(self):
        user = User.objects.create_user(username='repuser2', password='pass123', is_staff=True)
        perms = Permission.objects.filter(codename__in=['view_ncr', 'add_ncr', 'change_ncr'])
        user.user_permissions.add(*perms)
        self.client.login(username='repuser2', password='pass123')
        r = self.client.get(reverse('reports:export_pdf'))
        self.assertIn(r.status_code, [200, 501])

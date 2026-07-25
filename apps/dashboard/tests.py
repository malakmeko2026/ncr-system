from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission

User = get_user_model()

class DashboardViewTest(TestCase):
    def test_redirect_when_anonymous(self):
        r = self.client.get(reverse('dashboard:home'))
        self.assertEqual(r.status_code, 302)

    def test_ok_when_logged_in(self):
        user = User.objects.create_user(username='dashuser', password='pass123', is_staff=True)
        perms = Permission.objects.filter(codename__in=['view_ncr', 'add_ncr', 'change_ncr'])
        user.user_permissions.add(*perms)
        self.client.login(username='dashuser', password='pass123')
        r = self.client.get(reverse('dashboard:home'))
        self.assertEqual(r.status_code, 200)

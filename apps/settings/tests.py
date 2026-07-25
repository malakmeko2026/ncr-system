from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

User = get_user_model()

class SettingsViewTest(TestCase):
    def setUp(self):
        self.staff_user = User.objects.create_user(
            username='adminuser', password='pass123', is_staff=True
        )

    def test_redirect_when_anonymous(self):
        r = self.client.get(reverse('settings:dashboard'))
        self.assertEqual(r.status_code, 302)

    def test_redirect_when_not_staff(self):
        User.objects.create_user(username='regular', password='pass123', is_staff=False)
        self.client.login(username='regular', password='pass123')
        r = self.client.get(reverse('settings:dashboard'))
        self.assertEqual(r.status_code, 302)

    def test_ok_when_staff(self):
        self.client.login(username='adminuser', password='pass123')
        r = self.client.get(reverse('settings:dashboard'))
        self.assertEqual(r.status_code, 200)

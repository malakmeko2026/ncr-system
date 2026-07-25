from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

User = get_user_model()

class UserModelTest(TestCase):
    def test_user_creation(self):
        user = User.objects.create_user(username='testuser', password='12345')
        self.assertEqual(user.username, 'testuser')
        self.assertTrue(user.is_active)

    def test_user_roles(self):
        from apps.accounts.models import Role
        role = Role.objects.create(code='QUALITY', name='Quality')
        user = User.objects.create_user(username='roleuser', password='12345', role=role)
        self.assertEqual(user.role.code, 'QUALITY')


class LoginTest(TestCase):
    def test_login_page_status(self):
        r = self.client.get(reverse('accounts:login'))
        self.assertEqual(r.status_code, 200)

    def test_login_post_success(self):
        User.objects.create_user(username='logintest', password='pass123')
        r = self.client.post(reverse('accounts:login'), {'username': 'logintest', 'password': 'pass123'})
        self.assertEqual(r.status_code, 302)

    def test_login_post_fail(self):
        r = self.client.post(reverse('accounts:login'), {'username': 'wrong', 'password': 'wrong'})
        self.assertEqual(r.status_code, 200)

    def test_logout(self):
        User.objects.create_user(username='logoutuser', password='pass123')
        self.client.login(username='logoutuser', password='pass123')
        r = self.client.get(reverse('accounts:logout'))
        self.assertEqual(r.status_code, 302)

    def test_profile_requires_login(self):
        r = self.client.get(reverse('accounts:profile'))
        self.assertEqual(r.status_code, 302)

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from event.models import Category, Event


class LoginFlowTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='admin',
            password='secret123',
        )
        self.user.is_staff = True
        self.user.is_superuser = True
        self.user.save()

    def test_login_page_is_available_at_root(self):
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Login')

    def test_login_redirects_to_dashboard_after_success(self):
        response = self.client.post(
            reverse('login'),
            {'username': 'admin', 'password': 'secret123'},
            follow=True,
        )
        self.assertRedirects(response, '/dashboard/')
        self.assertContains(response, 'Admin Panel Dashboard')

    def test_create_event_page_renders(self):
        self.client.force_login(self.user)
        response = self.client.get('/dashboard/create-event.html')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Create Event')

    def test_create_category_page_creates_and_lists_category(self):
        self.client.force_login(self.user)
        response = self.client.post(
            '/dashboard/create-category.html',
            {'name': 'Music', 'description': 'Music events', 'status': 'active'},
            follow=True,
        )
        self.assertEqual(Category.objects.filter(name='Music').count(), 1)
        self.assertRedirects(response, '/dashboard/category-list.html')
        self.assertContains(response, 'Music')

    def test_create_event_page_creates_and_lists_event(self):
        category = Category.objects.create(name='Technology', description='Tech', status='active')
        self.client.force_login(self.user)
        response = self.client.post(
            '/dashboard/create-event.html',
            {
                'name': 'AI Meetup',
                'category': category.id,
                'start_date': '2026-08-01',
                'end_date': '2026-08-02',
                'venue': 'Main Hall',
                'description': 'AI meetup',
                'status': 'active',
            },
            follow=True,
        )
        self.assertEqual(Event.objects.filter(name='AI Meetup').count(), 1)
        self.assertRedirects(response, '/dashboard/event-list.html')
        self.assertContains(response, 'AI Meetup')

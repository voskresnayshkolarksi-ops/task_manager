from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from .models import Task


class TaskSecurityAndLogicTests(TestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(username='user1', password='password123')
        self.user2 = User.objects.create_user(username='user2', password='password123')
        self.task1 = Task.objects.create(
            owner=self.user1,
            title='Задача первого пользователя',
            priority=Task.PRIORITY_HIGH,
        )
        self.task2 = Task.objects.create(
            owner=self.user2,
            title='Задача второго пользователя',
            priority=Task.PRIORITY_LOW,
        )

    def test_login_required_for_tasks(self):
        response = self.client.get(reverse('tasks:task_list'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('users:login'), response.url)

    def test_task_list_filtered_by_owner(self):
        self.client.login(username='user1', password='password123')
        response = self.client.get(reverse('tasks:task_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Задача первого пользователя')
        self.assertNotContains(response, 'Задача второго пользователя')

    def test_owner_assigned_automatically_on_create(self):
        self.client.login(username='user1', password='password123')
        response = self.client.post(
            reverse('tasks:task_create'),
            {
                'title': 'Новая задача',
                'description': 'Описание',
                'priority': Task.PRIORITY_MEDIUM,
                'completed': False,
            },
        )
        self.assertEqual(response.status_code, 302)
        created_task = Task.objects.get(title='Новая задача')
        self.assertEqual(created_task.owner, self.user1)

    def test_cannot_edit_foreign_task(self):
        self.client.login(username='user1', password='password123')
        url = reverse('tasks:task_edit', args=[self.task2.id])
        self.assertEqual(self.client.get(url).status_code, 404)
        response_post = self.client.post(url, {'title': 'Взломано', 'priority': Task.PRIORITY_HIGH})
        self.assertEqual(response_post.status_code, 404)
        self.task2.refresh_from_db()
        self.assertEqual(self.task2.title, 'Задача второго пользователя')

    def test_cannot_delete_foreign_task(self):
        self.client.login(username='user1', password='password123')
        url = reverse('tasks:task_delete', args=[self.task2.id])
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(Task.objects.filter(id=self.task2.id).exists())

    def test_nonexistent_id_returns_404(self):
        self.client.login(username='user1', password='password123')
        self.assertEqual(self.client.get(reverse('tasks:task_edit', args=[99999])).status_code, 404)

    def test_toggle_task_status(self):
        self.client.login(username='user1', password='password123')
        self.assertFalse(self.task1.completed)
        response = self.client.post(reverse('tasks:task_toggle', args=[self.task1.id]))
        self.assertEqual(response.status_code, 302)
        self.task1.refresh_from_db()
        self.assertTrue(self.task1.completed)

    def test_cannot_delete_via_get(self):
        self.client.login(username='user1', password='password123')
        response = self.client.get(reverse('tasks:task_delete', args=[self.task1.id]))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Task.objects.filter(id=self.task1.id).exists())

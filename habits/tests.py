import calendar
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Habit, HabitCompletion


class DeleteHabitTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass',
        )
        self.client.force_login(self.user)
        self.completed_habit = Habit.objects.create(
            user=self.user,
            name='Drink water',
            is_completed=True,
        )

    def test_delete_habit_removes_completed_habit(self):
        response = self.client.post(
            reverse('delete_habit', args=[self.completed_habit.id])
        )

        self.assertRedirects(response, reverse('dashboard'))
        self.assertFalse(
            Habit.objects.filter(id=self.completed_habit.id).exists()
        )
        messages = list(get_messages(response.wsgi_request))
        self.assertIn(
            'Habit deleted successfully',
            [str(message) for message in messages],
        )

    def test_get_delete_habit_does_not_remove_habit(self):
        response = self.client.get(
            reverse('delete_habit', args=[self.completed_habit.id])
        )

        self.assertRedirects(response, reverse('dashboard'))
        self.assertTrue(
            Habit.objects.filter(id=self.completed_habit.id).exists()
        )


class WeeklyProgressTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='progressuser',
            password='testpass',
        )
        self.client.force_login(self.user)

    def test_weekly_progress_tracks_today_and_yesterday_separately(self):
        today = date.today()
        yesterday = today - timedelta(days=1)
        scheduled_name = today.strftime('%A')
        yesterday_name = yesterday.strftime('%A')

        morning_walk = Habit.objects.create(
            user=self.user,
            name='Morning walk',
            is_completed=False,
            days_of_week=[scheduled_name, yesterday_name],
        )
        Habit.objects.filter(id=morning_walk.id).update(
            created_at=yesterday,
        )
        Habit.objects.create(
            user=self.user,
            name='Read',
            is_completed=False,
            days_of_week=[scheduled_name],
        )
        HabitCompletion.objects.create(
            habit=morning_walk,
            date=yesterday,
        )

        response = self.client.get(reverse('statistics'))
        weekly_progress = response.context['weekly_progress']
        today_progress = next(
            day for day in weekly_progress
            if day['date'] == today
        )
        yesterday_progress = next(
            day for day in weekly_progress
            if day['date'] == yesterday
        )

        self.assertEqual(today_progress['percentage'], 0)
        self.assertEqual(yesterday_progress['percentage'], 100)


class DashboardMonthlyTrackerTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username='dashboarduser',
            password='testpass',
        )
        self.client.force_login(user)
        self.user = user

    def test_dashboard_summarizes_progress_and_builds_month_cells(self):
        today = date.today()
        weekday = today.strftime('%A')
        completed_habit = Habit.objects.create(
            user=self.user,
            name='Morning walk',
            is_completed=True,
            days_of_week=[weekday],
        )
        Habit.objects.create(
            user=self.user,
            name='Read',
            is_completed=False,
            days_of_week=[weekday],
        )
        HabitCompletion.objects.create(
            habit=completed_habit,
            date=today,
        )

        response = self.client.get(reverse('dashboard'))
        habits = list(response.context['habits'])
        completed_row = next(
            habit for habit in habits
            if habit.name == 'Morning walk'
        )
        today_cell = next(
            cell for cell in completed_row.month_cells
            if cell['date'] == today
        )

        self.assertEqual(response.context['daily_progress']['percentage'], 50)
        self.assertEqual(response.context['weekly_progress']['percentage'], 50)
        self.assertEqual(response.context['monthly_progress']['percentage'], 50)
        self.assertEqual(completed_row.month_progress['percentage'], 100)
        self.assertTrue(today_cell['is_completed'])
        self.assertContains(response, 'Monthly habit tracker')
        self.assertContains(response, "Today's progress")
        self.assertContains(response, "This week's progress")
        self.assertContains(response, "This month's progress")
        self.assertEqual(
            len(response.context['month_days']),
            calendar.monthrange(today.year, today.month)[1],
        )


class AccountAccessTests(TestCase):
    def test_landing_page_offers_sign_in_and_sign_up(self):
        response = self.client.get(reverse('landing'))

        self.assertContains(response, 'HabitFlow')
        self.assertContains(response, 'Build Better Habits,')
        self.assertContains(response, 'One Day at a Time')
        self.assertContains(response, 'Sign in')
        self.assertContains(response, 'Login')
        self.assertContains(response, 'Sign Up')
        self.assertContains(response, 'Get Started')
        self.assertContains(response, 'name="email"')
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'Forgot password?')
        self.assertContains(response, 'id="sign-up" hidden')

    def test_sign_up_view_shows_only_the_create_account_form(self):
        response = self.client.get(reverse('landing'), {'form': 'signup'})

        self.assertEqual(response.context['active_form'], 'signup')
        self.assertContains(response, 'id="sign-in" hidden')
        self.assertContains(response, 'id="sign-up"')

    def test_signup_creates_user_and_signs_them_in(self):
        response = self.client.post(
            reverse('landing'),
            {
                'form_type': 'signup',
                'username': 'newuser',
                'email': 'new@example.com',
                'password': 'LongUniquePass!582',
                'confirm_password': 'LongUniquePass!582',
            },
        )

        self.assertRedirects(response, reverse('dashboard'))
        self.assertTrue(
            get_user_model().objects.filter(username='newuser').exists()
        )
        self.assertEqual(
            int(self.client.session['_auth_user_id']),
            get_user_model().objects.get(username='newuser').pk,
        )

    def test_signin_accepts_email(self):
        user = get_user_model().objects.create_user(
            username='existinguser',
            email='existing@example.com',
            password='LongUniquePass!582',
        )

        response = self.client.post(
            reverse('landing'),
            {
                'form_type': 'signin',
                'identifier': user.email,
                'password': 'LongUniquePass!582',
            },
        )

        self.assertRedirects(response, reverse('dashboard'))
        self.assertEqual(
            int(self.client.session['_auth_user_id']),
            user.pk,
        )

    def test_dashboard_redirects_to_landing_when_signed_out(self):
        response = self.client.get(reverse('dashboard'))

        self.assertRedirects(
            response,
            f"{reverse('landing')}?next={reverse('dashboard')}",
        )


class ThemePreferenceTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username='themeuser',
            password='testpass',
        )
        self.client.force_login(user)

    def test_dark_mode_is_applied_and_persists_across_pages(self):
        response = self.client.post(
            reverse('settings'),
            {'theme': 'dark'},
        )

        self.assertContains(response, 'data-theme="dark"')
        self.assertContains(response, 'value="dark" checked')

        response = self.client.get(reverse('dashboard'))
        self.assertContains(response, 'data-theme="dark"')

    def test_invalid_theme_does_not_replace_saved_preference(self):
        self.client.post(reverse('settings'), {'theme': 'dark'})
        response = self.client.post(
            reverse('settings'),
            {'theme': 'invalid'},
        )

        self.assertContains(response, 'data-theme="dark"')


class PasswordResetTests(TestCase):
    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'
    )
    def test_password_reset_sends_link_to_registered_email(self):
        get_user_model().objects.create_user(
            username='resetuser',
            email='reset@example.com',
            password='OldStrongPass!927',
        )

        response = self.client.post(
            reverse('password_reset'),
            {'email': 'reset@example.com'},
        )

        self.assertRedirects(response, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['reset@example.com'])
        self.assertIn('/reset/', mail.outbox[0].body)

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'
    )
    def test_unknown_email_gets_same_confirmation_without_sending_email(self):
        response = self.client.post(
            reverse('password_reset'),
            {'email': 'unknown@example.com'},
        )

        self.assertRedirects(response, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 0)

from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy
from . import views


urlpatterns = [
    path('', views.landing_page, name='landing'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('sign-out/', views.sign_out, name='sign_out'),
    path(
        'password-reset/',
        auth_views.PasswordResetView.as_view(
            template_name='habits/password_reset_form.html',
            email_template_name='habits/password_reset_email.html',
            subject_template_name='habits/password_reset_subject.txt',
            success_url=reverse_lazy('password_reset_done'),
        ),
        name='password_reset',
    ),
    path(
        'password-reset/done/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='habits/password_reset_done.html',
        ),
        name='password_reset_done',
    ),
    path(
        'reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='habits/password_reset_confirm.html',
            success_url=reverse_lazy('password_reset_complete'),
        ),
        name='password_reset_confirm',
    ),
    path(
        'reset/done/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='habits/password_reset_complete.html',
        ),
        name='password_reset_complete',
    ),
    path('add/', views.add_habit, name='add_habit'),
    path('my-habits/', views.my_habits, name='my_habits'),
    path('calendar/', views.calendar_view, name='calendar'),
    path('settings/', views.settings_view, name='settings'),
    path('statistics/', views.statistics_view, name='statistics'),
    path('complete/<int:habit_id>/', views.complete_habit, name='complete_habit'),
    path('delete/<int:habit_id>/', views.delete_habit, name='delete_habit'),
]

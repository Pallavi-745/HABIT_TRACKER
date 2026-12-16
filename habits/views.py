import calendar
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Habit, HabitCompletion


def landing_page(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    active_form = request.GET.get('form', 'signin')
    if active_form not in ('signin', 'signup'):
        active_form = 'signin'

    if request.method == 'POST':
        active_form = request.POST.get('form_type', 'signup')
        User = get_user_model()

        if active_form == 'signup':
            username = request.POST.get('username', '').strip()
            email = request.POST.get('email', '').strip().lower()
            password = request.POST.get('password', '')
            confirm_password = request.POST.get('confirm_password', '')

            if not username or not email or not password:
                messages.error(request, 'Please fill in all required fields.')
            elif User.objects.filter(username__iexact=username).exists():
                messages.error(request, 'That username is already taken.')
            elif User.objects.filter(email__iexact=email).exists():
                messages.error(request, 'An account with that email already exists.')
            elif password != confirm_password:
                messages.error(request, 'The passwords do not match.')
            else:
                try:
                    validate_email(email)
                    validate_password(
                        password,
                        User(username=username, email=email),
                    )
                except ValidationError as error:
                    for message in error.messages:
                        messages.error(request, message)
                else:
                    user = User.objects.create_user(
                        username=username,
                        email=email,
                        password=password,
                    )
                    login(request, user)
                    return redirect('dashboard')
        elif active_form == 'signin':
            identifier = request.POST.get('identifier', '').strip()
            password = request.POST.get('password', '')
            user_model = get_user_model()
            user_record = user_model.objects.filter(
                email__iexact=identifier
            ).first()
            if user_record is None:
                user_record = user_model.objects.filter(
                    username__iexact=identifier
                ).first()

            user = None
            if user_record is not None:
                user = authenticate(
                    request,
                    username=user_record.get_username(),
                    password=password,
                )

            if user is None:
                messages.error(request, 'Invalid username/email or password.')
            else:
                login(request, user)
                return redirect('dashboard')
        else:
            messages.error(request, 'Choose sign in or sign up to continue.')
            active_form = 'signin'

    return render(
        request,
        'habits/landing.html',
        {'active_form': active_form},
    )


@require_POST
def sign_out(request):
    logout(request)
    return redirect('landing')


def _is_habit_scheduled_on(habit, scheduled_date):
    selected_days = habit.days_of_week or []
    return (
        not selected_days
        or calendar.day_name[scheduled_date.weekday()] in selected_days
    )


@login_required
def dashboard(request):
    habits = Habit.objects.filter(user=request.user)
    today = date.today()
    month_start = date(today.year, today.month, 1)
    week_start = today - timedelta(days=today.weekday())
    today_completed_ids = set(
        HabitCompletion.objects.filter(
            habit__in=habits,
            date=today,
        ).values_list('habit_id', flat=True)
    )

    for habit in habits:
        is_completed_today = habit.id in today_completed_ids
        if habit.is_completed != is_completed_today:
            habit.is_completed = is_completed_today
            habit.save(update_fields=['is_completed'])

    completed_on = set(
        HabitCompletion.objects.filter(
            habit__in=habits,
            date__gte=min(week_start, month_start),
            date__lte=today,
        ).values_list('habit_id', 'date')
    )
    month_day_count = calendar.monthrange(today.year, today.month)[1]
    month_dates = [
        date(today.year, today.month, day_number)
        for day_number in range(1, month_day_count + 1)
    ]
    month_elapsed_dates = [
        progress_date for progress_date in month_dates
        if progress_date <= today
    ]
    weekly_dates = [
        week_start + timedelta(days=offset)
        for offset in range((today - week_start).days + 1)
    ]

    def progress_for(dates, scheduled_habits=None):
        if scheduled_habits is None:
            scheduled_habits = habits

        scheduled_count = 0
        completed_count = 0
        for habit in scheduled_habits:
            created_date = habit.created_at.date()
            for progress_date in dates:
                if (
                    progress_date >= created_date
                    and _is_habit_scheduled_on(habit, progress_date)
                ):
                    scheduled_count += 1
                    if (habit.id, progress_date) in completed_on:
                        completed_count += 1

        percentage = (
            round(completed_count / scheduled_count * 100)
            if scheduled_count else 0
        )
        return {
            'percentage': percentage,
            'completed': completed_count,
            'scheduled': scheduled_count,
        }

    for habit in habits:
        cells = []
        for cell_date in month_dates:
            is_completed = (habit.id, cell_date) in completed_on
            cells.append({
                'date': cell_date,
                'is_today': cell_date == today,
                'is_scheduled': (
                    cell_date >= habit.created_at.date()
                    and _is_habit_scheduled_on(habit, cell_date)
                ),
                'is_completed': is_completed,
            })
        habit.month_cells = cells
        habit.month_progress = progress_for(
            month_elapsed_dates,
            [habit],
        )

    total_habits = habits.count()
    completed_habits = habits.filter(is_completed=True).count()
    pending_habits = total_habits - completed_habits
    daily_progress = progress_for([today])
    weekly_progress = progress_for(weekly_dates)
    monthly_progress = progress_for(month_elapsed_dates)

    context = {
        'habits': habits,
        'total_habits': total_habits,
        'completed_habits': completed_habits,
        'pending_habits': pending_habits,
        'daily_progress': daily_progress,
        'weekly_progress': weekly_progress,
        'monthly_progress': monthly_progress,
        'month_name': calendar.month_name[today.month],
        'month_year': today.year,
        'month_days': month_dates,
        'today': today,
    }

    return render(request, 'habits/dashboard.html', context)


@login_required
def my_habits(request):
    habits = Habit.objects.filter(user=request.user)
    return render(request, 'habits/my_habits.html', {'habits': habits})


@login_required
def settings_view(request):
    if request.method == 'POST':
        theme = request.POST.get('theme')
        if theme in ('light', 'dark'):
            request.session['theme'] = theme

    context = {
        'user': request.user,
        'theme': request.session.get('theme', 'light'),
    }
    return render(request, 'habits/settings.html', context)


@login_required
def statistics_view(request):
    habits = Habit.objects.filter(user=request.user)
    total_habits = habits.count()
    completed_habits = habits.filter(is_completed=True).count()
    pending_habits = habits.filter(is_completed=False).count()
    completion_percentage = 0
    weekly_progress = []

    if total_habits > 0:
        completion_percentage = round(
            (completed_habits / total_habits) * 100
        )

    today = date.today()
    weekly_dates = [
        today - timedelta(days=offset)
        for offset in range(6, -1, -1)
    ]
    weekly_start = weekly_dates[0]
    completed_on = set(
        HabitCompletion.objects.filter(
            habit__in=habits,
            date__gte=weekly_start,
            date__lte=today,
        ).values_list('habit_id', 'date')
    )

    for progress_date in weekly_dates:
        scheduled_habits = [
            habit for habit in habits
            if (
                habit.created_at.date() <= progress_date
                and _is_habit_scheduled_on(habit, progress_date)
            )
        ]
        day_percentage = 0

        if scheduled_habits:
            scheduled_habit_ids = {
                habit.id for habit in scheduled_habits
            }
            completed_habit_ids = {
                habit_id for habit_id, completed_date in completed_on
                if (
                    completed_date == progress_date
                    and habit_id in scheduled_habit_ids
                )
            }

            day_percentage = round(
                (len(completed_habit_ids) / len(scheduled_habits)) * 100
            )

        weekly_progress.append({
            'day': progress_date.strftime('%a'),
            'date': progress_date,
            'percentage': day_percentage,
        })

    context = {
        'total_habits': total_habits,
        'completed_habits': completed_habits,
        'pending_habits': pending_habits,
        'completion_percentage': completion_percentage,
        'weekly_progress': weekly_progress,
    }
    return render(request, 'habits/statistics.html', context)


@login_required
def calendar_view(request):
    today = date.today()

    try:
        year = int(request.GET.get('year', today.year))
        month = int(request.GET.get('month', today.month))
    except ValueError:
        year = today.year
        month = today.month

    if month < 1:
        month = 12
        year -= 1
    elif month > 12:
        month = 1
        year += 1

    calendar_weeks = []
    for week in calendar.monthcalendar(year, month):
        calendar_week = []
        for day_number in week:
            calendar_week.append({
                'day': day_number,
                'is_today': (
                    day_number != 0
                    and year == today.year
                    and month == today.month
                    and day_number == today.day
                ),
            })
        calendar_weeks.append(calendar_week)

    previous_month = date(year, month, 1)
    if month == 1:
        previous_year = year - 1
        previous_month_number = 12
    else:
        previous_year = year
        previous_month_number = month - 1

    if month == 12:
        next_year = year + 1
        next_month_number = 1
    else:
        next_year = year
        next_month_number = month + 1

    context = {
        'month_name': calendar.month_name[month],
        'year': year,
        'calendar_weeks': calendar_weeks,
        'previous_year': previous_year,
        'previous_month': previous_month_number,
        'next_year': next_year,
        'next_month': next_month_number,
    }
    return render(request, 'habits/calendar.html', context)


@login_required
def add_habit(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        description = request.POST.get('description', '')
        reminder_time = request.POST.get('reminder_time')
        days_of_week = request.POST.getlist('days_of_week')
        if reminder_time == '':
            reminder_time = None

        Habit.objects.create(
            user=request.user,
            name=name,
            description=description,
            reminder_time=reminder_time,
            days_of_week=days_of_week,
        )

        return redirect('dashboard')

    return redirect('dashboard')


@login_required
@require_POST
def complete_habit(request, habit_id):
    habit = get_object_or_404(Habit, id=habit_id, user=request.user)
    habit.is_completed = True
    habit.save()
    HabitCompletion.objects.update_or_create(
        habit=habit,
        date=date.today(),
    )
    return redirect('dashboard')


@login_required
def delete_habit(request, habit_id):
    habit = get_object_or_404(Habit, id=habit_id, user=request.user)

    if request.method == 'POST':
        habit.delete()
        messages.success(request, 'Habit deleted successfully')

    return redirect('dashboard')

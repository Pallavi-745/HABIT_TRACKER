from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('habits', '0004_habit_days_of_week'),
    ]

    operations = [
        migrations.CreateModel(
            name='HabitCompletion',
            fields=[
                ('id', models.BigAutoField(
                    auto_created=True,
                    primary_key=True,
                    serialize=False,
                    verbose_name='ID',
                )),
                ('date', models.DateField()),
                ('habit', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='completion_records',
                    to='habits.habit',
                )),
            ],
            options={
                'unique_together': {('habit', 'date')},
            },
        ),
    ]

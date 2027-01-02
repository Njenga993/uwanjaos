from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("federation", "0002_competition_entries_open"),
    ]

    operations = [
        migrations.AddField(
            model_name="competition",
            name="allow_instalments",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="competition",
            name="min_deposit_percent",
            field=models.PositiveSmallIntegerField(
                default=50, help_text="Smallest first payment, as a percent of the fee (1 to 99)."
            ),
        ),
        migrations.AddField(
            model_name="competition",
            name="balance_due_on",
            field=models.DateField(
                blank=True, null=True, help_text="The whole fee must be paid by this date."
            ),
        ),
        migrations.AddField(
            model_name="competition",
            name="lock_lineups_when_overdue",
            field=models.BooleanField(
                default=False,
                help_text="Clubs with an unpaid balance after the due date cannot save lineups.",
            ),
        ),
    ]

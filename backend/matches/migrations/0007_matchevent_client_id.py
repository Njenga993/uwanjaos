from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("matches", "0006_lineup_lineupentry_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="matchevent",
            name="client_id",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
        migrations.AddConstraint(
            model_name="matchevent",
            constraint=models.UniqueConstraint(
                condition=models.Q(("client_id", ""), _negated=True),
                fields=("fixture", "client_id"),
                name="uniq_event_client_id_per_fixture",
            ),
        ),
    ]

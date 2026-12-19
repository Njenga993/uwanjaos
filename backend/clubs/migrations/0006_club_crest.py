import clubs.models
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("clubs", "0005_alter_squadmember_options_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="club",
            name="crest",
            field=models.ImageField(blank=True, upload_to=clubs.models.club_crest_path),
        ),
    ]

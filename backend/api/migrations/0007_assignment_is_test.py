from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0006_schedule_online_link'),
    ]

    operations = [
        migrations.AddField(
            model_name='assignment',
            name='is_test',
            field=models.BooleanField(default=False),
        ),
    ]

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0003_course_details'),
    ]

    operations = [
        migrations.AddField(
            model_name='courseinvite',
            name='max_uses',
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='courseinvite',
            name='uses',
            field=models.PositiveIntegerField(default=0),
        ),
    ]

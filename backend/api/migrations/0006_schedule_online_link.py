from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0005_lesson_pdf_progress'),
    ]

    operations = [
        migrations.AddField(
            model_name='schedule',
            name='online_link',
            field=models.URLField(blank=True),
        ),
    ]

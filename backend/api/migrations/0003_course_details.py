from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0002_course_is_blocked'),
    ]

    operations = [
        migrations.AddField(
            model_name='course',
            name='address',
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name='course',
            name='cover',
            field=models.ImageField(blank=True, null=True, upload_to='course_covers/'),
        ),
        migrations.AddField(
            model_name='course',
            name='end_date',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='course',
            name='format',
            field=models.CharField(
                choices=[('online', 'Онлайн'), ('offline', 'Офлайн')],
                default='online',
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name='course',
            name='start_date',
            field=models.DateField(blank=True, null=True),
        ),
    ]

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0007_assignment_is_test'),
    ]

    operations = [
        migrations.AddField(
            model_name='submission',
            name='file',
            field=models.FileField(blank=True, null=True, upload_to='submission_files/'),
        ),
    ]

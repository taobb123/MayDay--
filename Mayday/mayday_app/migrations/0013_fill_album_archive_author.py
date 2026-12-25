from django.db import migrations
from django.db.models import F


def fill_archive_author(apps, schema_editor):
    Album = apps.get_model('mayday_app', 'Album')
    Album.objects.update(archive_author=F('artist'))


def clear_archive_author(apps, schema_editor):
    Album = apps.get_model('mayday_app', 'Album')
    Album.objects.update(archive_author='')


class Migration(migrations.Migration):

    dependencies = [
        ('mayday_app', '0012_album_archive_author'),
    ]

    operations = [
        migrations.RunPython(fill_archive_author, clear_archive_author),
    ]

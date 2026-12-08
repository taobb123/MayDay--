from collections import Counter

from django.db import migrations


def _pinyin_fields(artist: str):
    if not artist:
        return '', ''
    try:
        from pypinyin import Style, lazy_pinyin

        pinyin = ''.join(lazy_pinyin(artist, style=Style.NORMAL))
        initial = pinyin[0].upper() if pinyin else artist[0].upper()
        return pinyin[:255], initial[:1]
    except Exception:
        return '', ''


def _dirs_under_music(path: str):
    if not path:
        return None
    parts = path.replace('/', '\\').split('\\')
    if 'Music' not in parts:
        return None
    music_index = parts.index('Music')
    return [part.strip() for part in parts[music_index + 1:-1] if part.strip()]


def fill_artist_from_folder(apps, schema_editor):
    Album = apps.get_model('mayday_app', 'Album')
    Song = apps.get_model('mayday_app', 'Song')
    from mayday_app.scanner import folder_artist_from_parts

    for album in Album.objects.all():
        artists = []
        for path in Song.objects.filter(album_id=album.pk).values_list('original_path', flat=True):
            dirs = _dirs_under_music(path or '')
            if not dirs:
                continue
            artist = folder_artist_from_parts(dirs)
            if artist:
                artists.append(artist[:100])
        if not artists:
            continue
        winner = Counter(artists).most_common(1)[0][0]
        if winner == (album.artist or ''):
            continue
        if Album.objects.filter(artist=winner, name=album.name).exclude(pk=album.pk).exists():
            continue
        album.artist = winner
        album.artist_pinyin, album.artist_initial = _pinyin_fields(winner)
        album.save(update_fields=['artist', 'artist_pinyin', 'artist_initial'])


class Migration(migrations.Migration):

    dependencies = [
        ('mayday_app', '0010_album_artist_and_optional_release_date'),
    ]

    operations = [
        migrations.RunPython(fill_artist_from_folder, migrations.RunPython.noop),
    ]

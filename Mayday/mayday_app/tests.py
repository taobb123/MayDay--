import tempfile
from datetime import date
from pathlib import Path

from django.test import Client, TestCase

from mayday_app.models import Album, Song
from mayday_app.scanner import MusicScanner, folder_artist_from_parts


class ScriptedScanner(MusicScanner):
    def __init__(self, tags_by_stem):
        super().__init__()
        self.tags_by_stem = tags_by_stem

    def extract_metadata(self, file_path: str):
        stem = Path(file_path).stem
        data = {
            'title': None,
            'artist': None,
            'album': None,
            'track_number': None,
            'duration': None,
            'release_date': None,
        }
        data.update(self.tags_by_stem.get(stem, {}))
        if not data.get('title'):
            data['title'] = stem
        return data


class FolderLayoutScanTests(TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _touch(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'')

    def _songs_by_title(self, root: Path, tags=None):
        scanner = ScriptedScanner(tags or {})
        scanner.scan_directory(str(root))
        return {song.title: song for song in Song.objects.select_related('album')}

    def test_library_uses_parent_as_artist_and_folder_as_album(self):
        library = self.root / 'Music'
        self._touch(library / '五月天' / '2000 - 爱情万岁' / '01.flac')
        self._touch(library / '五月天' / '2005 - 知足' / '台版' / 'CD1 - Sky' / '02.flac')
        self._touch(library / '五月天' / '2011 - 第二人生' / '明日版' / '03.flac')
        self._touch(library / '五月天' / '2003 - 时光机' / 'CD1' / '04.flac')
        self._touch(library / '五月天' / '散曲.flac')
        self._touch(library / '郑秀文' / '简繁.flac')
        self._touch(library / '周杰伦' / '2012-十二新作' / '05.flac')
        self._touch(library / '各种音乐榜单' / '周杰伦合集' / '2008-魔杰座' / '06.flac')

        songs = self._songs_by_title(library, {
            '01': {
                'title': '为什么',
                'artist': '不是五月天',
                'album': '别的专辑',
                'release_date': date(2000, 7, 7),
            },
            '散曲': {
                'title': '标签歌',
                'artist': '鄭秀文',
                'album': '标签专辑',
                'track_number': 8,
            },
            '简繁': {
                'title': '信者得爱',
                'artist': '鄭秀文',
                'album': None,
            },
            '02': {'title': '疯狂世界', 'artist': '五月天', 'album': '不该用的专辑名'},
        })

        studio = songs['为什么']
        self.assertEqual(studio.artist, '五月天')
        self.assertEqual(studio.album.name, '爱情万岁')
        self.assertEqual(studio.album.artist, '五月天')
        self.assertEqual(studio.album.release_date, date(2000, 7, 7))

        self.assertEqual(songs['疯狂世界'].album.name, '知足 (台版)')
        self.assertEqual(songs['疯狂世界'].artist, '五月天')
        self.assertEqual(songs['03'].album.name, '第二人生 (明日版)')
        self.assertEqual(songs['04'].album.name, '时光机')
        self.assertNotIn('CD1', songs['04'].album.name)

        loose = songs['标签歌']
        self.assertEqual(loose.artist, '鄭秀文')
        self.assertEqual(loose.album.name, '标签专辑')
        self.assertEqual(loose.album.artist, '鄭秀文')
        self.assertEqual(loose.track_number, 8)
        self.assertEqual(songs['信者得爱'].artist, '郑秀文')
        self.assertIsNone(songs['信者得爱'].album)

        self.assertEqual(songs['05'].artist, '周杰伦')
        self.assertEqual(songs['05'].album.name, '十二新作')
        self.assertEqual(songs['05'].album.release_date, date(2012, 1, 1))

        self.assertEqual(songs['06'].artist, '周杰伦合集')
        self.assertEqual(songs['06'].album.name, '魔杰座')
        self.assertEqual(songs['06'].album.release_date, date(2008, 1, 1))

        self.assertEqual(
            Album.objects.filter(artist='五月天', name='爱情万岁').count(),
            1,
        )
        self.assertFalse(Album.objects.filter(name='别的专辑').exists())

    def test_scanning_artist_folder_keeps_that_folder_as_artist(self):
        artist_root = self.root / '郑秀文'
        self._touch(artist_root / '2001 - 人生海海' / 'CD1' / '苹果.flac')
        self._touch(artist_root / '单曲.flac')
        songs = self._songs_by_title(artist_root, {
            '单曲': {
                'title': '信者得爱',
                'artist': '鄭秀文',
                'album': '直播单曲',
            },
            '苹果': {'title': '一颗苹果', 'artist': '别人', 'album': '别的'},
        })
        self.assertEqual(songs['一颗苹果'].artist, '郑秀文')
        self.assertEqual(songs['一颗苹果'].album.name, '人生海海')
        self.assertEqual(songs['一颗苹果'].album.artist, '郑秀文')
        loose = songs['信者得爱']
        self.assertEqual(loose.artist, '郑秀文')
        self.assertEqual(loose.album.name, '直播单曲')

    def test_same_album_name_stays_separate_per_artist(self):
        library = self.root / 'Music'
        self._touch(library / '五月天' / '同名' / 'a.flac')
        self._touch(library / '周杰伦' / '2001 - 同名' / 'b.flac')
        songs = self._songs_by_title(library)
        self.assertEqual(songs['a'].album.artist, '五月天')
        self.assertEqual(songs['b'].album.artist, '周杰伦')
        self.assertEqual(songs['b'].album.name, '同名')
        self.assertEqual(Album.objects.filter(name='同名').count(), 2)

    def test_rescan_updates_same_file_and_keeps_existing_release_date(self):
        Album.objects.create(
            name='愛情萬歲',
            artist='五月天',
            release_date=date(2000, 7, 7),
        )
        library = self.root / 'Music'
        audio = library / '五月天' / '2000 - 爱情万岁' / '为什么.flac'
        self._touch(audio)
        self._songs_by_title(library, {'为什么': {'title': '为什么'}})
        self.assertEqual(Album.objects.filter(artist='五月天').count(), 1)
        album = Album.objects.get(artist='五月天')
        self.assertEqual(album.name, '愛情萬歲')
        self.assertEqual(album.release_date, date(2000, 7, 7))
        song = Song.objects.get()
        self.assertEqual(song.album_id, album.id)
        self._songs_by_title(library, {'为什么': {'title': '为什么'}})
        self.assertEqual(Song.objects.count(), 1)

    def test_folder_artist_from_parts(self):
        self.assertEqual(
            folder_artist_from_parts(['五月天', '2008 - 大开天窗']),
            '五月天',
        )
        self.assertEqual(
            folder_artist_from_parts(['五月天', '2005 - 知足', '台版', 'CD1 - Sky']),
            '五月天',
        )
        self.assertEqual(folder_artist_from_parts(['郑秀文']), '郑秀文')
        self.assertEqual(
            folder_artist_from_parts(['各种音乐榜单', '周杰伦合集', '2008-魔杰座']),
            '周杰伦合集',
        )

    def test_album_page_renders_without_release_date(self):
        album = Album.objects.create(name='没啥好说', artist='方大同')
        Song.objects.create(title='一百种表情', artist='方大同', album=album)
        client = Client()
        list_response = client.get('/albums/')
        detail_response = client.get(f'/album/{album.id}/')
        self.assertEqual(list_response.status_code, 200)
        self.assertContains(list_response, '方大同')
        self.assertContains(list_response, '没啥好说')
        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, '方大同')
        self.assertNotContains(detail_response, '发行日期')

    def test_album_description_lines_have_reading_space(self):
        album = Album.objects.create(
            name='Feel So Good',
            artist='郑秀文',
            description='第一段介绍。\n\n第二段介绍。',
        )
        response = Client().get(f'/album/{album.id}/')
        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn('class="album-description"', content)
        self.assertIn('<p>第一段介绍。</p>', content)
        self.assertIn('<p>第二段介绍。</p>', content)
        self.assertNotIn('<p><p>', content)

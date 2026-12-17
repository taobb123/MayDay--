"""
文件扫描模块 - 使用代理模式和委托模式

目录规则（相对本次扫描的根目录）：
- 歌手文件夹 / 专辑文件夹 / 歌曲：歌手取专辑文件夹的上一级，专辑取专辑文件夹。
- 专辑文件夹若以「2000 - 」或「2012-」开头，年份写入发行日期，专辑名用后半段。
- 专辑内的 CD1、CD1 - Sky、台版、明日版不单独当歌手。碟片目录忽略；
  台版、引进版、明日版、末日版并进专辑名，例如「第二人生 (明日版)」。
- 直接放在歌手文件夹里的歌曲不把该文件夹当专辑，改读文件标签。
"""
from __future__ import annotations
import os
import re
from datetime import date
from pathlib import Path
from typing import List, Dict, Any, Optional
from mutagen import File as MutagenFile
from mutagen.id3 import ID3NoHeaderError
from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Count
from .interfaces import MusicScannerInterface
from .models import Song, Album

_DISC_RE = re.compile(
    r'^(?:cd|disc|disk)\s*\d+(?:\s*[-–—._].*|\s*\(.*\))?$',
    re.IGNORECASE,
)
_YEAR_PREFIX_RE = re.compile(
    r'^(?P<year>(?:19|20)\d{2})\s*[-–—._]\s*(?P<title>.+)$'
)
_EDITION_FOLDERS = {'台版', '引进版', '港版', '日版', '韩版', '明日版', '末日版'}
_CJK_RE = re.compile(r'[\u4e00-\u9fff]')


def _has_cjk(text: Optional[str]) -> bool:
    return bool(text and _CJK_RE.search(text))


def repair_mojibake(text: Optional[str]) -> Optional[str]:
    """把被当成 Latin-1 的 GBK/Big5 标签还原成中文。已有汉字的文本保持原样。"""
    if not text or _has_cjk(text):
        return text
    raw = None
    for codec in ('latin-1', 'cp1252'):
        try:
            raw = text.encode(codec)
            break
        except UnicodeEncodeError:
            continue
    if raw is None:
        return text
    for codec in ('gb18030', 'big5'):
        try:
            repaired = raw.decode(codec)
        except UnicodeDecodeError:
            continue
        if _has_cjk(repaired):
            return repaired
    return text


def artist_identity_key(artist: str) -> str:
    """用于关联同一歌手的不同写法（如简繁体）"""
    pinyin, _ = _generate_pinyin_fields(artist)
    if pinyin:
        return pinyin.lower()
    return (artist or '').strip().lower()


def _generate_pinyin_fields(artist: str) -> tuple[str, str]:
    """生成歌手的拼音和首字母"""
    try:
        from pypinyin import lazy_pinyin, Style
        
        if not artist:
            return '', ''
        
        # 生成拼音
        pinyin_list = lazy_pinyin(artist, style=Style.NORMAL)
        pinyin = ''.join(pinyin_list)
        
        # 获取首字母
        if pinyin:
            initial = pinyin[0].upper()
        else:
            # 如果是英文，直接取首字母
            initial = artist[0].upper() if artist else ''
        
        return pinyin, initial
    except ImportError:
        # 如果pypinyin未安装，返回空字符串
        return '', ''


def _is_disc_folder(name: str) -> bool:
    cleaned = (name or '').strip()
    if not cleaned:
        return False
    if cleaned.casefold() == 'bonus':
        return True
    return bool(_DISC_RE.match(cleaned))


def _peel_wrappers(dirs: List[str]) -> tuple[List[str], Optional[str]]:
    """去掉末尾的碟片目录；版本目录（台版、明日版）返回给专辑名。"""
    peeled = [part.strip() for part in dirs if part and part.strip()]
    while peeled and _is_disc_folder(peeled[-1]):
        peeled.pop()
    edition = None
    if len(peeled) >= 2 and peeled[-1] in _EDITION_FOLDERS:
        edition = peeled.pop()
    return peeled, edition


def _split_album_folder(name: str) -> tuple[str, Optional[date]]:
    """「2000 - 爱情万岁」「2012-十二新作」拆成专辑名和年份。"""
    cleaned = (name or '').strip()
    match = _YEAR_PREFIX_RE.match(cleaned)
    if not match:
        return cleaned, None
    title = match.group('title').strip()
    if not title:
        return cleaned, None
    try:
        stamped = date(int(match.group('year')), 1, 1)
    except ValueError:
        stamped = None
    return title, stamped


def folder_artist_from_parts(dirs: List[str]) -> Optional[str]:
    """从 Music 之下的目录层级得到歌手：专辑文件夹的上一级，散曲则是所在文件夹。"""
    peeled, _edition = _peel_wrappers(dirs)
    if len(peeled) >= 2:
        return peeled[-2]
    if len(peeled) == 1:
        return peeled[0]
    return None


def _album_title(folder_name: str, edition: Optional[str]) -> tuple[str, Optional[date]]:
    title, stamped = _split_album_folder(folder_name)
    if edition:
        title = f'{title} ({edition})'
    return title, stamped


def _parse_release_date(value: Any) -> Optional[date]:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    match = re.match(r'(\d{4})(?:[-/.]?(\d{2})(?:[-/.]?(\d{2}))?)?', text)
    if not match:
        return None
    year = int(match.group(1))
    month = int(match.group(2) or 1) or 1
    day = int(match.group(3) or 1) or 1
    try:
        return date(year, month, day)
    except ValueError:
        try:
            return date(year, 1, 1)
        except ValueError:
            return None


def _normalize_name(name: str) -> str:
    return (name or '').replace(' ', '').replace('　', '').strip().casefold()


class MusicScanner(MusicScannerInterface):
    """音乐扫描器实现 - 使用委托模式处理不同文件格式"""
    
    # 支持的音频格式
    SUPPORTED_FORMATS = {'.mp3', '.flac', '.wav', '.m4a', '.aac', '.ogg'}
    
    def __init__(self, directory_path: Optional[str] = None):
        self.directory_path = directory_path or settings.MUSIC_DIRECTORY
        self._scan_root: Optional[str] = None
        self._library_mode = False
        self._path_index: Optional[Dict[str, int]] = None
        self._album_exact: Dict[tuple, Album] = {}
        self._album_pinyin: Dict[tuple, List[Album]] = {}
    
    def _dir_key(self, path: Path) -> Path:
        try:
            return path.resolve()
        except (OSError, RuntimeError):
            return path.absolute()
    
    def _relative_dirs(self, file_path: Path) -> List[str]:
        if not self._scan_root:
            return []
        root = self._dir_key(Path(self._scan_root))
        try:
            relative = self._dir_key(file_path).relative_to(root)
        except ValueError:
            return []
        return [part.strip() for part in relative.parts[:-1] if part.strip()]
    
    def _detect_library_mode(self, files: List[Path]) -> bool:
        """扫描根下若出现「文件夹/专辑/歌曲」，根目录是曲库；否则根目录本身是歌手。"""
        for file_path in files:
            peeled, _edition = _peel_wrappers(self._relative_dirs(file_path))
            if len(peeled) >= 2:
                return True
        return False
    
    def _classify(self, file_path: Path) -> Dict[str, Any]:
        dirs = self._relative_dirs(file_path)
        peeled, edition = _peel_wrappers(dirs)
        root_name = Path(self._scan_root).name.strip() if self._scan_root else ''
        if len(peeled) >= 2:
            album_name, folder_date = _album_title(peeled[-1], edition)
            return {
                'source': 'folder',
                'artist': peeled[-2],
                'album': album_name,
                'folder_date': folder_date,
                'artist_fallback': peeled[-2],
            }
        if len(peeled) == 1:
            if self._library_mode:
                return {
                    'source': 'tags',
                    'artist': None,
                    'album': None,
                    'folder_date': None,
                    'artist_fallback': peeled[0],
                }
            album_name, folder_date = _album_title(peeled[0], edition)
            return {
                'source': 'folder',
                'artist': root_name,
                'album': album_name,
                'folder_date': folder_date,
                'artist_fallback': root_name,
            }
        return {
            'source': 'tags',
            'artist': None,
            'album': None,
            'folder_date': None,
            'artist_fallback': None if self._library_mode else root_name,
        }
    
    def _resolve_tagged_artist(self, tag_artist: Optional[str], fallback: Optional[str]) -> str:
        """散曲优先用标签；标签与所在歌手文件夹只是简繁差异时，用文件夹名。"""
        folder = (fallback or '').strip()
        tag = (tag_artist or '').strip()
        if tag and folder and artist_identity_key(tag) == artist_identity_key(folder):
            return folder[:100]
        if tag:
            return tag[:100]
        if folder:
            return folder[:100]
        return '未知艺术家'
    
    def _path_variants(self, file_path: Path) -> List[str]:
        """生成用于匹配的路径变体（resolve / absolute）"""
        variants: List[str] = []
        for getter in (lambda: file_path.resolve(), lambda: file_path.absolute()):
            try:
                variants.append(str(getter()))
            except (OSError, RuntimeError):
                pass
        return list(dict.fromkeys(variants))
    
    def _build_path_index(self) -> None:
        """扫描前构建路径索引，加速按路径查找"""
        self._path_index = {}
        for row in Song.objects.exclude(original_path='').values('id', 'original_path'):
            path = row['original_path']
            self._path_index[path] = row['id']
            if os.name == 'nt':
                self._path_index[os.path.normcase(path)] = row['id']
    
    def _find_song_by_path(self, path_variants: List[str]) -> Optional[Song]:
        """仅按文件路径查找已有歌曲（避免标题+艺术家误匹配其它文件）"""
        for path_str in path_variants:
            song = Song.objects.filter(original_path=path_str).first()
            if song:
                return song
            if self._path_index is not None:
                song_id = self._path_index.get(path_str)
                if song_id is None and os.name == 'nt':
                    song_id = self._path_index.get(os.path.normcase(path_str))
                if song_id is not None:
                    return Song.objects.filter(pk=song_id).first()
        return None
    
    def _remember_album(self, album: Album) -> None:
        identity = artist_identity_key(album.artist or '')
        norm = _normalize_name(album.name)
        self._album_exact[(identity, norm)] = album
        pinyin, _initial = _generate_pinyin_fields(norm)
        if not pinyin:
            return
        bucket = self._album_pinyin.setdefault((identity, pinyin.lower()), [])
        if all(item.pk != album.pk for item in bucket):
            bucket.append(album)
    
    def _build_album_index(self) -> None:
        self._album_exact = {}
        self._album_pinyin = {}
        for album in Album.objects.all():
            self._remember_album(album)
    
    def _find_album(self, name: str, artist: str) -> Optional[Album]:
        identity = artist_identity_key(artist)
        norm = _normalize_name(name)
        exact = self._album_exact.get((identity, norm))
        if exact is not None:
            return exact
        pinyin, _initial = _generate_pinyin_fields(norm)
        if pinyin:
            hits = self._album_pinyin.get((identity, pinyin.lower()), [])
            if len(hits) == 1:
                return hits[0]
        if identity:
            blank = self._album_exact.get(('', norm))
            if blank is not None and not (blank.artist or '').strip():
                return blank
        return None
    
    def _get_or_create_album(
        self,
        name: str,
        artist: str,
        release_date: Optional[date] = None,
    ) -> Optional[Album]:
        cleaned_name = (name or '').strip()[:200]
        cleaned_artist = (artist or '').strip()[:100]
        if not cleaned_name:
            return None
        album = self._find_album(cleaned_name, cleaned_artist)
        if album is None:
            album = Album(
                name=cleaned_name,
                artist=cleaned_artist,
                release_date=release_date,
            )
            try:
                with transaction.atomic():
                    album.save()
            except IntegrityError:
                album = Album.objects.filter(artist=cleaned_artist, name=cleaned_name).first()
                if album is None:
                    return None
            self._remember_album(album)
            return album
        changed = False
        if not (album.artist or '').strip() and cleaned_artist:
            album.artist = cleaned_artist
            changed = True
        if album.release_date is None and release_date is not None:
            album.release_date = release_date
            changed = True
        if changed:
            album.save()
            self._remember_album(album)
        return album
    
    def scan_directory(self, directory_path: str) -> List[Song]:
        """扫描目录并返回歌曲列表"""
        songs = []
        path = Path(directory_path)
        
        if not path.exists():
            return songs
        
        self._scan_root = str(path)
        audio_files = [
            file_path for file_path in path.rglob('*')
            if file_path.is_file() and file_path.suffix.lower() in self.SUPPORTED_FORMATS
        ]
        self._library_mode = self._detect_library_mode(audio_files)
        self._build_path_index()
        self._build_album_index()
        try:
            for file_path in audio_files:
                try:
                    metadata = self.extract_metadata(str(file_path))
                    if metadata:
                        song = self._create_or_update_song(file_path, metadata)
                        if song:
                            songs.append(song)
                except Exception as e:
                    print(f"Error processing {file_path}: {e}")
            self._drop_missing_songs(path, {song.pk for song in songs})
        finally:
            self._scan_root = None
            self._library_mode = False
            self._path_index = None
            self._album_exact = {}
            self._album_pinyin = {}
        
        return songs
    
    def extract_metadata(self, file_path: str) -> Dict[str, Any]:
        """提取音频文件元数据 - 委托给mutagen库。歌手和专辑由目录规则决定。"""
        try:
            audio_file = MutagenFile(file_path)
            if audio_file is None:
                return {
                    'title': Path(file_path).stem,
                    'artist': None,
                    'album': None,
                    'track_number': None,
                    'duration': None,
                    'release_date': None,
                }
            
            tag_artist = (
                self._get_tag(audio_file, 'TPE1')
                or self._get_tag(audio_file, 'ARTIST')
                or self._get_tag(audio_file, 'artist')
            )
            tag_album = (
                self._get_tag(audio_file, 'TALB')
                or self._get_tag(audio_file, 'ALBUM')
                or self._get_tag(audio_file, 'album')
            )
            stem = Path(file_path).stem
            title = (
                self._get_tag(audio_file, 'TIT2')
                or self._get_tag(audio_file, 'TITLE')
                or self._get_tag(audio_file, 'title')
                or stem
            )
            if _has_cjk(stem) and not _has_cjk(title):
                title = stem
            metadata = {
                'title': title,
                'artist': (tag_artist or '').strip() or None,
                'album': (tag_album or '').strip() or None,
                'track_number': self._get_tag(audio_file, 'TRCK') or self._get_tag(audio_file, 'TRACKNUMBER'),
                'duration': audio_file.info.length if hasattr(audio_file.info, 'length') else None,
                'release_date': _parse_release_date(
                    self._get_tag(audio_file, 'TDRC')
                    or self._get_tag(audio_file, 'TYER')
                    or self._get_tag(audio_file, 'DATE')
                    or self._get_tag(audio_file, 'date')
                    or self._get_tag(audio_file, 'YEAR')
                    or self._get_tag(audio_file, 'year')
                ),
            }
            
            # 清理track_number
            if metadata['track_number']:
                try:
                    # 处理 "1/10" 格式
                    track_num = str(metadata['track_number']).split('/')[0]
                    metadata['track_number'] = int(track_num)
                except (ValueError, AttributeError):
                    metadata['track_number'] = None
            
            return metadata
        except (ID3NoHeaderError, Exception) as e:
            # 记录错误但不中断扫描（使用警告级别，因为这不是严重错误）
            error_msg = str(e)
            if 'sync' in error_msg.lower() or 'mpeg' in error_msg.lower():
                print(f"⚠️ 无法提取元数据（文件格式可能不标准）: {Path(file_path).name}")
            else:
                print(f"⚠️ 元数据提取失败: {Path(file_path).name} - {error_msg}")
            
            # 返回基本元数据，确保文件仍然可以被添加到数据库
            return {
                'title': Path(file_path).stem,
                'artist': None,
                'album': None,
                'track_number': None,
                'duration': None,
                'release_date': None,
            }
    
    def _get_tag(self, audio_file, tag_name: str) -> Optional[str]:
        """获取标签值 - 委托方法"""
        try:
            if tag_name in audio_file:
                value = audio_file[tag_name][0]
                return repair_mojibake(str(value)) if value else None
        except (KeyError, IndexError, AttributeError):
            pass
        return None
    
    def _create_or_update_song(self, file_path: Path, metadata: Dict[str, Any]) -> Optional[Song]:
        """创建或更新歌曲记录"""
        try:
            placement = self._classify(file_path)
            if placement['source'] == 'folder':
                artist = ((placement.get('artist') or '').strip() or '未知艺术家')[:100]
                album_name = (placement.get('album') or '').strip()
                release_date = metadata.get('release_date') or placement.get('folder_date')
                album = self._get_or_create_album(album_name, artist, release_date)
            else:
                artist = self._resolve_tagged_artist(
                    metadata.get('artist'),
                    placement.get('artist_fallback'),
                )
                album_name = (metadata.get('album') or '').strip()
                if album_name:
                    album = self._get_or_create_album(
                        album_name,
                        artist,
                        metadata.get('release_date'),
                    )
                else:
                    album = None
            
            path_variants = self._path_variants(file_path)
            original_path_str = path_variants[0] if path_variants else str(file_path)
            
            # 仅按路径匹配已有记录，避免标题+艺术家误关联到其它文件
            song = self._find_song_by_path(path_variants)
            
            artist_pinyin, artist_initial = _generate_pinyin_fields(artist)
            title = ((metadata.get('title') or '').strip() or file_path.stem)[:200]
            
            if song:
                # 更新现有记录
                song.title = title
                song.artist = artist
                song.artist_pinyin = artist_pinyin
                song.artist_initial = artist_initial
                song.album = album
                song.duration = metadata.get('duration')
                song.track_number = metadata.get('track_number')
                song.original_path = original_path_str  # 更新路径
                song.save()
                if self._path_index is not None:
                    self._path_index[original_path_str] = song.pk
                    if os.name == 'nt':
                        self._path_index[os.path.normcase(original_path_str)] = song.pk
            else:
                # 创建新记录
                song = Song.objects.create(
                    title=title,
                    artist=artist,
                    artist_pinyin=artist_pinyin,
                    artist_initial=artist_initial,
                    album=album,
                    duration=metadata.get('duration'),
                    track_number=metadata.get('track_number'),
                    original_path=original_path_str,
                )
                if self._path_index is not None:
                    self._path_index[original_path_str] = song.pk
                    if os.name == 'nt':
                        self._path_index[os.path.normcase(original_path_str)] = song.pk
            
            return song
        except Exception as e:
            print(f"Error creating song record: {e}")
            return None

    def _drop_missing_songs(self, root: Path, seen_ids: set) -> None:
        """扫描范围内文件已不在磁盘上的歌曲，从专辑里去掉。"""
        try:
            root_key = os.path.normcase(str(root.resolve()))
        except (OSError, RuntimeError):
            root_key = os.path.normcase(str(root))
        prefix = root_key if root_key.endswith(os.sep) else root_key + os.sep
        stale_ids = []
        album_ids = set()
        for song in Song.objects.exclude(original_path='').only('id', 'original_path', 'album_id'):
            if song.pk in seen_ids:
                continue
            stored = os.path.normcase(os.path.abspath(song.original_path))
            if stored != root_key and not stored.startswith(prefix):
                continue
            if os.path.isfile(song.original_path):
                continue
            stale_ids.append(song.pk)
            if song.album_id:
                album_ids.add(song.album_id)
        if not stale_ids:
            return
        Song.objects.filter(pk__in=stale_ids).delete()
        if album_ids:
            Album.objects.filter(pk__in=album_ids).annotate(
                song_count=Count('songs'),
            ).filter(song_count=0).delete()


class MusicScannerProxy:
    """音乐扫描器代理 - 实现代理模式，添加缓存和日志功能"""
    
    def __init__(self, scanner: MusicScannerInterface):
        self._scanner = scanner
        self._cache: Dict[str, List[Song]] = {}
    
    def scan_directory(self, directory_path: str, use_cache: bool = True) -> List[Song]:
        """扫描目录（带缓存）"""
        if use_cache and directory_path in self._cache:
            return self._cache[directory_path]
        
        songs = self._scanner.scan_directory(directory_path)
        
        if use_cache:
            self._cache[directory_path] = songs
        
        return songs
    
    def extract_metadata(self, file_path: str) -> Dict[str, Any]:
        """提取元数据（委托给真实对象）"""
        return self._scanner.extract_metadata(file_path)
    
    def clear_cache(self):
        """清除缓存"""
        self._cache.clear()

"""歌词按原来的歌名包含关系匹配；同名歌有多个版本时，优先选版本一致的那一份。"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, Optional

_LYRIC_EXTENSIONS = {'.txt', '.lrc', '.lyric', '.lyrics'}
_CREDIT_SPLIT = re.compile(r'[&_、/,]|feat\.?|ft\.?', re.IGNORECASE)
_BRACKET_RE = re.compile(r'[\[(（【]([^)\]）】]*)[\]）】)]')
_VERSION_WORD_RE = re.compile(
    r'live|remix|acoustic|demo|instrumental|unplugged|karaoke|ktv|现场|演唱会|伴奏|混音|原声',
    re.IGNORECASE,
)
_MATCH_THRESHOLD = 60


def _norm(text: Optional[str]) -> str:
    return re.sub(r'[^\w]', '', (text or '').lower())


def _artist_in_credit(credit: str, artist: str) -> bool:
    artist_n = _norm(artist)
    if not artist_n:
        return False
    return any(_norm(part) == artist_n for part in _CREDIT_SPLIT.split(credit))


def _peel_artist_credit(stem: str, artist: str) -> Optional[str]:
    """去掉文件名末尾的「- 歌手」或「-歌手」，留下带版本信息的歌名。"""
    if not (artist or '').strip():
        return None
    for separator in (' - ', '-'):
        if separator not in stem:
            continue
        title_part, credit = stem.rsplit(separator, 1)
        if title_part.strip() and _artist_in_credit(credit, artist):
            return title_part.strip()
    return None


def _version_tokens(text: str) -> frozenset:
    """括号里的内容和 Live、现场这类词，用来区分同名歌的不同版本。"""
    tokens = set()
    for inner in _BRACKET_RE.findall(text or ''):
        normed = _norm(inner)
        if normed:
            tokens.add(normed)
    outside = _BRACKET_RE.sub(' ', text or '')
    for word in _VERSION_WORD_RE.findall(outside):
        tokens.add(_norm(word))
    return frozenset(tokens)


def _containment_score(left: str, right: str) -> int:
    """原来的匹配：相同 100，一方包含另一方则 60 到 100。"""
    if not left or not right:
        return 0
    if left == right:
        return 100
    if right in left:
        return int(80 + len(right) / len(left) * 20)
    if left in right:
        return int(60 + len(left) / len(right) * 20)
    return 0


def lyric_match_score(stem: str, title: str, artist: str = '') -> int:
    """按原来的歌名包含关系打分。文件名只在歌名后多了这位歌手时记 90。"""
    title_n = _norm(title)
    if not title_n:
        return 0
    peeled = _peel_artist_credit(stem, artist)
    if peeled and _norm(peeled) == title_n:
        return 90
    score = _containment_score(_norm(stem), title_n)
    if peeled:
        score = max(score, _containment_score(_norm(peeled), title_n))
    return score


def _ranked_lyric_files(paths: Iterable[Path], title: str, artist: str = ''):
    song_key = _version_tokens(title)
    ranked = []
    for path in paths:
        if not path.is_file() or path.suffix.lower() not in _LYRIC_EXTENSIONS:
            continue
        score = lyric_match_score(path.stem, title, artist)
        if score < _MATCH_THRESHOLD:
            continue
        compared = _peel_artist_credit(path.stem, artist) or path.stem
        aligned = _version_tokens(compared) == song_key
        ranked.append((path, score, aligned))
    return ranked


def choose_lyric_file(paths: Iterable[Path], title: str, artist: str = '') -> Optional[Path]:
    """先用原来的规则找出能配上的歌词，同名多版本时优先选版本一致的一份。"""
    ranked = _ranked_lyric_files(paths, title, artist)
    if not ranked:
        return None
    aligned = [item for item in ranked if item[2]]
    pool = aligned or ranked
    pool.sort(key=lambda item: (-item[1], len(item[0].stem)))
    return pool[0][0]


def choose_song_for_lyric(stem: str, songs: Iterable):
    """一份歌词配给最合适的歌：版本一致优先，否则退回原来的最高分。"""
    best = None
    best_key = None
    for song in songs:
        score = lyric_match_score(stem, song.title, song.artist)
        if score < _MATCH_THRESHOLD:
            continue
        compared = _peel_artist_credit(stem, song.artist) or stem
        aligned = _version_tokens(compared) == _version_tokens(song.title)
        key = (aligned, score)
        if best is None or key > best_key:
            best = song
            best_key = key
    return best

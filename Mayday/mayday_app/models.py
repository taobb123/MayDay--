"""
数据模型 - 使用组合而非继承
"""
from __future__ import annotations
from django.db import models
from django.core.validators import FileExtensionValidator
from datetime import datetime
from typing import Optional, List, Dict, Any, TYPE_CHECKING

if TYPE_CHECKING:
    from .interfaces import (
        TimeTunnelItem, AlbumInterface, SongInterface, 
        TourInterface, QuoteInterface, ImageInterface
    )


class Album(models.Model):
    """专辑模型 - 实现AlbumInterface"""
    name = models.CharField(max_length=200, verbose_name='专辑名称')
    archive_author = models.CharField(max_length=100, blank=True, default='', verbose_name='归档作者')
    artist = models.CharField(max_length=100, blank=True, default='', verbose_name='歌手')
    artist_pinyin = models.CharField(max_length=255, blank=True, default='', verbose_name='歌手拼音')
    artist_initial = models.CharField(max_length=1, blank=True, default='', verbose_name='歌手首字母')
    release_date = models.DateField(null=True, blank=True, verbose_name='发行日期')
    cover_image = models.ImageField(upload_to='albums/', null=True, blank=True, verbose_name='封面图片')
    description = models.TextField(blank=True, verbose_name='描述')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-release_date', 'name']
        verbose_name = '专辑'
        verbose_name_plural = '专辑'
        constraints = [
            models.UniqueConstraint(fields=['artist', 'name'], name='uniq_album_artist_name'),
        ]
    
    def __str__(self):
        if self.artist:
            return f'{self.artist} - {self.name}'
        return self.name

    def save(self, *args, **kwargs):
        """保存时同步歌手拼音，归档作者与歌手保持一致。"""
        self.archive_author = (self.artist or '').strip()[:100]
        if self.artist:
            try:
                from pypinyin import lazy_pinyin, Style

                pinyin_list = lazy_pinyin(self.artist, style=Style.NORMAL)
                pinyin = ''.join(pinyin_list)
                initial = pinyin[0].upper() if pinyin else (
                    self.artist[0].upper() if self.artist else ''
                )
                self.artist_pinyin = pinyin
                self.artist_initial = initial
            except ImportError:
                pass
        else:
            self.artist_pinyin = ''
            self.artist_initial = ''
        super().save(*args, **kwargs)
    
    # 实现AlbumInterface
    def get_date(self) -> datetime:
        if self.release_date:
            return datetime.combine(self.release_date, datetime.min.time())
        created = self.created_at
        if created is not None:
            return created.replace(tzinfo=None) if created.tzinfo else created
        return datetime.min
    
    def get_title(self) -> str:
        return self.name
    
    def get_content(self) -> Dict[str, Any]:
        return {
            'name': self.name,
            'artist': self.artist,
            'description': self.description,
            'cover_image': self.cover_image.url if self.cover_image else None,
            'release_date': self.release_date.isoformat() if self.release_date else None,
        }
    
    def get_type(self) -> str:
        return 'album'
    
    def get_release_date(self) -> datetime:
        return self.get_date()
    
    def get_songs(self) -> List['Song']:
        return list(self.songs.all())
    
    def get_cover_image(self) -> Optional[str]:
        return self.cover_image.url if self.cover_image else None


class Song(models.Model):
    """歌曲模型 - 实现SongInterface"""
    title = models.CharField(max_length=200, verbose_name='歌曲标题')
    artist = models.CharField(max_length=100, default='五月天', verbose_name='艺术家')
    artist_pinyin = models.CharField(max_length=255, blank=True, verbose_name='歌手拼音')
    artist_initial = models.CharField(max_length=1, blank=True, verbose_name='歌手首字母')
    album = models.ForeignKey(Album, on_delete=models.CASCADE, related_name='songs', null=True, blank=True, verbose_name='专辑')
    file_path = models.FileField(
        upload_to='songs/',
        validators=[FileExtensionValidator(allowed_extensions=['mp3', 'flac', 'wav', 'm4a'])],
        null=True,
        blank=True,
        verbose_name='音频文件（上传）'
    )
    original_path = models.CharField(max_length=500, blank=True, verbose_name='原始文件路径')
    duration = models.FloatField(null=True, blank=True, verbose_name='时长（秒）')
    track_number = models.IntegerField(null=True, blank=True, verbose_name='曲目编号')
    lyrics = models.TextField(blank=True, verbose_name='歌词')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['album', 'track_number', 'title']
        verbose_name = '歌曲'
        verbose_name_plural = '歌曲'
    
    def __str__(self):
        return f"{self.title} - {self.artist}"
    
    # 实现SongInterface
    def get_file_path(self) -> str:
        return self.file_path.path if hasattr(self.file_path, 'path') else str(self.file_path)
    
    def get_title(self) -> str:
        return self.title
    
    def get_artist(self) -> str:
        return self.artist
    
    def get_album(self) -> Optional[str]:
        return self.album.name if self.album else None
    
    def get_duration(self) -> Optional[float]:
        return self.duration
    
    def save(self, *args, **kwargs):
        """保存时自动填充/同步歌手拼音字段"""
        if self.artist:
            try:
                from pypinyin import lazy_pinyin, Style
                
                pinyin_list = lazy_pinyin(self.artist, style=Style.NORMAL)
                pinyin = ''.join(pinyin_list)
                initial = pinyin[0].upper() if pinyin else (
                    self.artist[0].upper() if self.artist else ''
                )
                # 艺术家变更时同步拼音，保证按歌手查询能关联到歌曲
                if not self.pk or self.artist_pinyin != pinyin:
                    self.artist_pinyin = pinyin
                    self.artist_initial = initial
            except ImportError:
                pass
        
        super().save(*args, **kwargs)


class Tour(models.Model):
    """巡回演出模型 - 实现TourInterface"""
    name = models.CharField(max_length=200, verbose_name='巡回演出名称')
    start_date = models.DateField(verbose_name='开始日期')
    end_date = models.DateField(null=True, blank=True, verbose_name='结束日期')
    description = models.TextField(blank=True, verbose_name='描述')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-start_date']
        verbose_name = '巡回演出'
        verbose_name_plural = '巡回演出'
    
    def __str__(self):
        return self.name
    
    # 实现TourInterface
    def get_date(self) -> datetime:
        return datetime.combine(self.start_date, datetime.min.time())
    
    def get_title(self) -> str:
        return self.name
    
    def get_content(self) -> Dict[str, Any]:
        return {
            'name': self.name,
            'description': self.description,
            'start_date': self.start_date.isoformat(),
            'end_date': self.end_date.isoformat() if self.end_date else None,
        }
    
    def get_type(self) -> str:
        return 'tour'
    
    def get_tour_name(self) -> str:
        return self.name
    
    def get_start_date(self) -> datetime:
        return self.get_date()
    
    def get_end_date(self) -> Optional[datetime]:
        return datetime.combine(self.end_date, datetime.min.time()) if self.end_date else None
    
    def get_venues(self) -> List[str]:
        return list(self.venues.values_list('name', flat=True))


class TourVenue(models.Model):
    """巡回演出场地"""
    tour = models.ForeignKey(Tour, on_delete=models.CASCADE, related_name='venues', verbose_name='巡回演出')
    name = models.CharField(max_length=200, verbose_name='场地名称')
    date = models.DateField(verbose_name='演出日期')
    city = models.CharField(max_length=100, blank=True, verbose_name='城市')
    
    class Meta:
        ordering = ['date']
        verbose_name = '演出场地'
        verbose_name_plural = '演出场地'
    
    def __str__(self):
        return f"{self.tour.name} - {self.name}"


class Quote(models.Model):
    """言论模型 - 实现QuoteInterface"""
    text = models.TextField(verbose_name='言论内容')
    author = models.CharField(max_length=100, blank=True, verbose_name='作者（成员）')
    source = models.CharField(max_length=200, blank=True, verbose_name='来源')
    date = models.DateField(verbose_name='日期')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-date']
        verbose_name = '言论'
        verbose_name_plural = '言论'
    
    def __str__(self):
        return f"{self.text[:50]}..."
    
    # 实现QuoteInterface
    def get_date(self) -> datetime:
        return datetime.combine(self.date, datetime.min.time())
    
    def get_title(self) -> str:
        return f"{self.author}的言论" if self.author else "言论"
    
    def get_content(self) -> Dict[str, Any]:
        return {
            'text': self.text,
            'author': self.author,
            'source': self.source,
        }
    
    def get_type(self) -> str:
        return 'quote'
    
    def get_quote_text(self) -> str:
        return self.text
    
    def get_source(self) -> Optional[str]:
        return self.source if self.source else None
    
    def get_author(self) -> Optional[str]:
        return self.author if self.author else None


class Image(models.Model):
    """图片模型 - 实现ImageInterface"""
    title = models.CharField(max_length=200, verbose_name='标题')
    image = models.ImageField(upload_to='images/', verbose_name='图片')
    caption = models.TextField(blank=True, verbose_name='说明')
    date = models.DateField(verbose_name='日期')
    album = models.ForeignKey(Album, on_delete=models.SET_NULL, null=True, blank=True, related_name='images', verbose_name='关联专辑')
    tour = models.ForeignKey(Tour, on_delete=models.SET_NULL, null=True, blank=True, related_name='images', verbose_name='关联巡回演出')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-date']
        verbose_name = '图片'
        verbose_name_plural = '图片'
    
    def __str__(self):
        return self.title
    
    # 实现ImageInterface
    def get_date(self) -> datetime:
        return datetime.combine(self.date, datetime.min.time())
    
    def get_title(self) -> str:
        return self.title
    
    def get_content(self) -> Dict[str, Any]:
        return {
            'title': self.title,
            'caption': self.caption,
            'image_url': self.image.url if self.image else None,
        }
    
    def get_type(self) -> str:
        return 'image'
    
    def get_image_path(self) -> str:
        return self.image.path if hasattr(self.image, 'path') else str(self.image)
    
    def get_caption(self) -> Optional[str]:
        return self.caption if self.caption else None


class Playlist(models.Model):
    """歌单模型"""
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='playlists', verbose_name='用户')
    name = models.CharField(max_length=200, verbose_name='歌单名称')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = '歌单'
        verbose_name_plural = '歌单'
        unique_together = [['user', 'name']]  # 同一用户不能有重名歌单
    
    def __str__(self):
        return f"{self.user.username} - {self.name}"
    
    def get_song_count(self):
        """获取歌单中的歌曲数量"""
        return self.songs.count()


class PlaylistSong(models.Model):
    """歌单与歌曲关联模型"""
    playlist = models.ForeignKey(Playlist, on_delete=models.CASCADE, related_name='songs', verbose_name='歌单')
    song = models.ForeignKey(Song, on_delete=models.CASCADE, related_name='playlists', verbose_name='歌曲')
    added_at = models.DateTimeField(auto_now_add=True, verbose_name='添加时间')
    
    class Meta:
        ordering = ['-added_at']
        verbose_name = '歌单歌曲'
        verbose_name_plural = '歌单歌曲'
        unique_together = [['playlist', 'song']]  # 同一歌单不能重复添加同一首歌曲
    
    def __str__(self):
        return f"{self.playlist.name} - {self.song.title}"


class MembershipProfile(models.Model):
    """用户会员资料（骨架：free / member，无真实支付）"""
    PLAN_FREE = 'free'
    PLAN_MEMBER = 'member'
    PLAN_CHOICES = [
        (PLAN_FREE, '免费'),
        (PLAN_MEMBER, '会员'),
    ]
    FREE_PLAYLIST_LIMIT = 5

    user = models.OneToOneField(
        'auth.User',
        on_delete=models.CASCADE,
        related_name='membership',
        verbose_name='用户',
    )
    plan = models.CharField(
        max_length=20,
        choices=PLAN_CHOICES,
        default=PLAN_FREE,
        verbose_name='套餐',
    )
    expires_at = models.DateTimeField(null=True, blank=True, verbose_name='会员到期时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '会员资料'
        verbose_name_plural = '会员资料'

    def __str__(self):
        return f"{self.user.username} · {self.plan}"

    @property
    def is_active_member(self) -> bool:
        if self.plan != self.PLAN_MEMBER:
            return False
        if self.expires_at is None:
            return True
        from django.utils import timezone
        return self.expires_at > timezone.now()

    def effective_plan(self) -> str:
        return self.PLAN_MEMBER if self.is_active_member else self.PLAN_FREE

    def playlist_limit(self):
        return None if self.is_active_member else self.FREE_PLAYLIST_LIMIT


class Favorite(models.Model):
    """用户收藏的歌曲"""
    user = models.ForeignKey(
        'auth.User',
        on_delete=models.CASCADE,
        related_name='favorites',
        verbose_name='用户',
    )
    song = models.ForeignKey(
        Song,
        on_delete=models.CASCADE,
        related_name='favorited_by',
        verbose_name='歌曲',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='收藏时间')

    class Meta:
        ordering = ['-created_at']
        verbose_name = '收藏'
        verbose_name_plural = '收藏'
        unique_together = [['user', 'song']]

    def __str__(self):
        return f"{self.user.username} ♡ {self.song.title}"


class MembershipOrder(models.Model):
    """会员支付订单（骨架：支持 mock / stripe）"""
    STATUS_PENDING = 'pending'
    STATUS_PAID = 'paid'
    STATUS_FAILED = 'failed'
    STATUS_CANCELED = 'canceled'
    STATUS_CHOICES = [
        (STATUS_PENDING, '待支付'),
        (STATUS_PAID, '已支付'),
        (STATUS_FAILED, '失败'),
        (STATUS_CANCELED, '已取消'),
    ]

    PROVIDER_MOCK = 'mock'
    PROVIDER_STRIPE = 'stripe'
    PROVIDER_CHOICES = [
        (PROVIDER_MOCK, '演示'),
        (PROVIDER_STRIPE, 'Stripe'),
    ]

    user = models.ForeignKey(
        'auth.User',
        on_delete=models.CASCADE,
        related_name='membership_orders',
        verbose_name='用户',
    )
    provider = models.CharField(max_length=20, choices=PROVIDER_CHOICES, default=PROVIDER_MOCK)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    amount_cents = models.PositiveIntegerField(default=990, verbose_name='金额（分）')
    currency = models.CharField(max_length=10, default='cny', verbose_name='币种')
    days = models.PositiveIntegerField(default=30, verbose_name='开通天数')
    external_id = models.CharField(max_length=200, blank=True, verbose_name='外部单号')
    fulfilled = models.BooleanField(default=False, verbose_name='已履约开通')
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = '会员订单'
        verbose_name_plural = '会员订单'

    def __str__(self):
        return f'#{self.id} {self.user.username} {self.provider}/{self.status}'

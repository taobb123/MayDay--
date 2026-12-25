"""
Django管理后台配置
"""
from django.contrib import admin
from .models import Album, Song, Tour, TourVenue, Quote, Image, Playlist, PlaylistSong, MembershipProfile, Favorite, MembershipOrder


@admin.register(Album)
class AlbumAdmin(admin.ModelAdmin):
    list_display = ['name', 'archive_author', 'artist', 'release_date', 'song_count']
    list_filter = ['archive_author', 'release_date', 'artist']
    search_fields = ['name', 'archive_author', 'artist', 'description']
    date_hierarchy = 'release_date'
    
    def get_queryset(self, request):
        """优化查询，预加载歌曲"""
        qs = super().get_queryset(request)
        return qs.prefetch_related('songs')
    
    def song_count(self, obj):
        """获取歌曲数量，使用预加载的数据"""
        if hasattr(obj, '_prefetched_objects_cache') and 'songs' in obj._prefetched_objects_cache:
            return len(obj._prefetched_objects_cache['songs'])
        return obj.songs.count()
    song_count.short_description = '歌曲数量'


@admin.register(Song)
class SongAdmin(admin.ModelAdmin):
    list_display = ['title', 'artist', 'album', 'track_number', 'duration']
    list_filter = ['album', 'artist']
    search_fields = ['title', 'artist']
    ordering = ['album', 'track_number']
    
    def get_queryset(self, request):
        """优化查询，预加载专辑"""
        qs = super().get_queryset(request)
        return qs.select_related('album')


@admin.register(Tour)
class TourAdmin(admin.ModelAdmin):
    list_display = ['name', 'start_date', 'end_date']
    list_filter = ['start_date']
    search_fields = ['name', 'description']
    date_hierarchy = 'start_date'


@admin.register(TourVenue)
class TourVenueAdmin(admin.ModelAdmin):
    list_display = ['tour', 'name', 'date', 'city']
    list_filter = ['tour', 'date', 'city']
    search_fields = ['name', 'city']


@admin.register(Quote)
class QuoteAdmin(admin.ModelAdmin):
    list_display = ['text_preview', 'author', 'date']
    list_filter = ['author', 'date']
    search_fields = ['text', 'author', 'source']
    date_hierarchy = 'date'
    
    def text_preview(self, obj):
        return obj.text[:50] + '...' if len(obj.text) > 50 else obj.text
    text_preview.short_description = '内容预览'


@admin.register(Image)
class ImageAdmin(admin.ModelAdmin):
    list_display = ['title', 'date', 'album', 'tour']
    list_filter = ['date', 'album', 'tour']
    search_fields = ['title', 'caption']
    date_hierarchy = 'date'


@admin.register(Playlist)
class PlaylistAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'song_count', 'created_at']
    list_filter = ['created_at', 'user']
    search_fields = ['name', 'user__username']
    date_hierarchy = 'created_at'
    
    def get_queryset(self, request):
        """优化查询，预加载歌曲"""
        qs = super().get_queryset(request)
        return qs.prefetch_related('songs')
    
    def song_count(self, obj):
        """获取歌曲数量"""
        if hasattr(obj, '_prefetched_objects_cache') and 'songs' in obj._prefetched_objects_cache:
            return len(obj._prefetched_objects_cache['songs'])
        return obj.songs.count()
    song_count.short_description = '歌曲数量'


@admin.register(PlaylistSong)
class PlaylistSongAdmin(admin.ModelAdmin):
    list_display = ['playlist', 'song', 'added_at']
    list_filter = ['added_at', 'playlist']
    search_fields = ['playlist__name', 'song__title', 'song__artist']
    date_hierarchy = 'added_at'
    
    def get_queryset(self, request):
        """优化查询"""
        qs = super().get_queryset(request)
        return qs.select_related('playlist', 'song')


@admin.register(MembershipProfile)
class MembershipProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'plan', 'expires_at', 'updated_at']
    list_filter = ['plan']
    search_fields = ['user__username']
    raw_id_fields = ['user']


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ['user', 'song', 'created_at']
    list_filter = ['created_at']
    search_fields = ['user__username', 'song__title', 'song__artist']
    raw_id_fields = ['user', 'song']


@admin.register(MembershipOrder)
class MembershipOrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'provider', 'status', 'amount_cents', 'days', 'fulfilled', 'created_at', 'paid_at']
    list_filter = ['provider', 'status', 'fulfilled']
    search_fields = ['user__username', 'external_id']
    raw_id_fields = ['user']


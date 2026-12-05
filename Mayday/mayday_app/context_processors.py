from .models import Playlist


def sidebar(request):
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated:
        playlists = []
    else:
        playlists = list(
            Playlist.objects.filter(user=user).order_by('-created_at').only('id', 'name')
        )
    return {'sidebar_playlists': playlists}

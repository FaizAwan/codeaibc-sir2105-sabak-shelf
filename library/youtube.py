import re
from urllib.parse import parse_qs, urlsplit

HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "www.youtube-nocookie.com", "youtube-nocookie.com"}
ID = re.compile(r"[A-Za-z0-9_-]{11}")


def parse_youtube_id(url):
    """Return the 11-character video ID, or None when the link is not a YouTube video."""
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
    except ValueError:
        return None
    if parts.scheme not in ("http", "https"):
        return None
    path = [p for p in parts.path.split("/") if p]
    video = ""
    if host in ("youtu.be", "www.youtu.be"):
        video = path[0] if path else ""
    elif host in HOSTS:
        if path == ["watch"]:
            video = parse_qs(parts.query).get("v", [""])[0]
        elif len(path) >= 2 and path[0] in ("shorts", "embed", "live", "v"):
            video = path[1]
    return video if ID.fullmatch(video) else None

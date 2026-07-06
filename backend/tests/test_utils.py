from app.services.youtube.utils import (
    clean_text,
    extract_video_id,
    format_timestamp,
    is_playlist_or_channel,
    is_video_id,
    normalize_youtube_url,
)


def test_extract_video_id_watch_url():
    assert extract_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"


def test_extract_video_id_short_url():
    assert extract_video_id("https://youtu.be/dQw4w9WgXcQ?t=10") == "dQw4w9WgXcQ"


def test_extract_video_id_shorts():
    assert extract_video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"


def test_extract_video_id_bare_id():
    assert extract_video_id("dQw4w9WgXcQ") == "dQw4w9WgXcQ"


def test_extract_video_id_channel_returns_none():
    assert extract_video_id("https://www.youtube.com/@somechannel") is None


def test_is_video_id():
    assert is_video_id("dQw4w9WgXcQ")
    assert not is_video_id("too-short")


def test_normalize_url():
    assert (
        normalize_youtube_url("dQw4w9WgXcQ")
        == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    )


def test_is_playlist_or_channel():
    assert is_playlist_or_channel("https://www.youtube.com/playlist?list=PL123")
    assert is_playlist_or_channel("https://www.youtube.com/@channel")
    assert not is_playlist_or_channel("https://youtu.be/dQw4w9WgXcQ")


def test_clean_text():
    assert clean_text("  hello\n  world\t ") == "hello world"


def test_format_timestamp():
    assert format_timestamp(None) == ""
    assert format_timestamp(75) == "1:15"
    assert format_timestamp(3725) == "1:02:05"

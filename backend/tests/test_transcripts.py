from app.services.youtube.transcripts import _is_rate_limit, parse_vtt

SAMPLE_VTT = """WEBVTT
Kind: captions
Language: en

00:00:00.000 --> 00:00:02.500
Hello and welcome

00:00:02.500 --> 00:00:05.000
to this video about <c>retrieval</c>

00:00:05.000 --> 00:00:07.000
to this video about retrieval
"""


def test_parse_vtt_basic():
    segments = parse_vtt(SAMPLE_VTT)
    assert len(segments) == 2  # third line is a duplicate and is dropped
    assert segments[0].text == "Hello and welcome"
    assert segments[0].start == 0.0
    assert segments[1].start == 2.5
    assert "retrieval" in segments[1].text
    assert "<c>" not in segments[1].text


def test_parse_vtt_empty():
    assert parse_vtt("WEBVTT\n\n") == []


def test_is_rate_limit():
    assert _is_rate_limit(Exception("HTTP Error 429: Too Many Requests"))
    assert not _is_rate_limit(Exception("not found"))

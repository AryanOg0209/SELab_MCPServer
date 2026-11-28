"""TQ-1 / FR-1.1 / FR-2.1 / FR-8.1: input validation."""

import pytest

from yt_mcp.errors import YtMcpError
from yt_mcp.validation import (
    optional_language,
    parse_channel_ref,
    parse_video_ref,
    require_choice,
    require_int,
    require_proposal_hash,
    require_proposal_id,
    require_text,
)


@pytest.mark.parametrize(
    "ref",
    [
        "pyBasics001",
        "https://www.youtube.com/watch?v=pyBasics001",
        "https://youtube.com/watch?v=pyBasics001&t=42s&list=PL123",
        "www.youtube.com/watch?v=pyBasics001",
        "https://youtu.be/pyBasics001?si=abc",
        "https://m.youtube.com/watch?v=pyBasics001",
        "https://www.youtube.com/shorts/pyBasics001",
        "https://www.youtube.com/embed/pyBasics001",
        "https://www.youtube.com/live/pyBasics001",
        "  pyBasics001  ",
    ],
)
def test_valid_video_refs(ref):
    assert parse_video_ref(ref) == "pyBasics001"


@pytest.mark.parametrize(
    "ref",
    [
        "",
        "short",
        "toolongvideoid123",
        "bad!chars**",
        "https://example.com/watch?v=pyBasics001",
        "https://www.youtube.com/watch?v=bad",
        "https://www.youtube.com/playlist?list=PL123",
        "https://evil.youtube.com.attacker.io/watch?v=pyBasics001",
        "x" * 400,
        None,
        12345,
    ],
)
def test_invalid_video_refs(ref):
    with pytest.raises(YtMcpError) as exc:
        parse_video_ref(ref)
    assert exc.value.code == "INVALID_VIDEO_REFERENCE"
    assert exc.value.next_action


@pytest.mark.parametrize(
    "ref,kind,value",
    [
        ("UCpyhub0000000000000000000"[:24], "id", "UCpyhub0000000000000000000"[:24]),
        ("@mlmentor", "handle", "@mlmentor"),
        ("@\u5b66\u7fd2", "handle", "@\u5b66\u7fd2"),
        ("https://www.youtube.com/@%E5%AD%A6%E7%BF%92/videos", "handle", "@\u5b66\u7fd2"),
        ("mlmentor", "handle", "@mlmentor"),
        ("https://www.youtube.com/@mlmentor", "handle", "@mlmentor"),
        ("https://www.youtube.com/@mlmentor/videos", "handle", "@mlmentor"),
        ("youtube.com/channel/UCpyhub00000000000000000", "id", "UCpyhub00000000000000000"),
        ("https://www.youtube.com/user/SomeUser", "username", "SomeUser"),
    ],
)
def test_valid_channel_refs(ref, kind, value):
    parsed = parse_channel_ref(ref)
    assert parsed.kind == kind
    assert parsed.value == value


@pytest.mark.parametrize(
    "ref",
    [
        "",
        "@x",
        "https://example.com/@mlmentor",
        "https://www.youtube.com/",
        "has spaces here",
        "ftp://www.youtube.com/@mlmentor",
        "https://www.youtube.com/@%FF",
    ],
)
def test_invalid_channel_refs(ref):
    with pytest.raises(YtMcpError) as exc:
        parse_channel_ref(ref)
    assert exc.value.code == "INVALID_CHANNEL_REFERENCE"


def test_custom_c_url_explains_alternative():
    with pytest.raises(YtMcpError) as exc:
        parse_channel_ref("https://www.youtube.com/c/SomeName")
    assert "handle" in exc.value.next_action


def test_require_int_bounds_and_types():
    assert require_int("n", 5, 1, 10) == 5
    for bad in (0, 11, True, "5", 2.5, None):
        with pytest.raises(YtMcpError) as exc:
            require_int("n", bad, 1, 10)
        assert exc.value.code == "INVALID_INPUT"


def test_text_language_choice_and_ids():
    assert require_text("topic", "  python\n\tdecorators ") == "python decorators"
    with pytest.raises(YtMcpError):
        require_text("topic", "x", 2, 10)
    assert optional_language("pt-BR") == "pt-BR"
    assert optional_language(None) is None
    for bad in ("english", "e", "en_US!", 5):
        with pytest.raises(YtMcpError):
            optional_language(bad)
    assert require_choice("privacy", "private", ("private", "public")) == "private"
    with pytest.raises(YtMcpError):
        require_choice("privacy", "PUBLIC", ("private", "public"))
    with pytest.raises(YtMcpError):
        require_proposal_id("not-hex")
    with pytest.raises(YtMcpError):
        require_proposal_hash("a" * 63)
    assert require_proposal_id("a" * 32) == "a" * 32

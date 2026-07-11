import pytest

from whatsapp_data_sdk import (
    PROXY_BASE_URL,
    RAPIDAPI_CACHE_HOST,
    RAPIDAPI_LIVE_HOST,
    ValidationError,
    resolve_config,
)


def test_defaults_to_proxy():
    cfg = resolve_config("k", session=object())
    assert cfg.transport == "proxy"
    assert cfg.live.base_url == PROXY_BASE_URL
    assert cfg.live.host is None
    assert cfg.cache.base_url == PROXY_BASE_URL


def test_rapidapi_hosts():
    cfg = resolve_config("k", transport="rapidapi", session=object())
    assert cfg.live.base_url == f"https://{RAPIDAPI_LIVE_HOST}"
    assert cfg.live.host == RAPIDAPI_LIVE_HOST
    assert cfg.cache.base_url == f"https://{RAPIDAPI_CACHE_HOST}"
    assert cfg.cache.host == RAPIDAPI_CACHE_HOST


def test_strips_trailing_slash():
    cfg = resolve_config("k", base_url="https://example.com/", session=object())
    assert cfg.live.base_url == "https://example.com"


def test_missing_key_raises():
    with pytest.raises(ValidationError):
        resolve_config("", session=object())


def test_bad_transport_raises():
    with pytest.raises(ValidationError):
        resolve_config("k", transport="nope", session=object())


def test_negative_retries_clamped():
    cfg = resolve_config("k", retries=-5, session=object())
    assert cfg.retries == 0

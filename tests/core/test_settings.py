from letterboxd_cw.core.settings import FetcherConfig


def test_proxy_without_scheme_gets_http_prefix() -> None:
    config = FetcherConfig(proxy="user:pass@host:1499")
    assert config.proxies() == ["http://user:pass@host:1499"]


def test_proxy_with_scheme_is_untouched() -> None:
    config = FetcherConfig(proxy="socks5://host:1080")
    assert config.proxies() == ["socks5://host:1080"]


def test_multiple_proxies_are_split_and_normalised() -> None:
    config = FetcherConfig(proxy="host1:80, http://host2:81")
    assert config.proxies() == ["http://host1:80", "http://host2:81"]


def test_no_proxy_returns_empty() -> None:
    assert FetcherConfig(proxy=None).proxies() == []

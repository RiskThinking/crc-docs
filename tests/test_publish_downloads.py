"""The dashboard delivery copies their files into the chat host's downloads folder."""

from __future__ import annotations

import importlib

import pytest

MODULES = ("tools.deliver_dashboard",)


@pytest.mark.parametrize("name", MODULES)
def test_publish_downloads_copies_into_the_first_host_folder(
    name, tmp_path, monkeypatch, capsys
):
    module = importlib.import_module(name)
    host = tmp_path / "mnt-data"
    host.mkdir()
    monkeypatch.setattr(module, "HOST_DOWNLOADS", (tmp_path / "missing", host))
    source = tmp_path / "page.html"
    source.write_text("<html></html>")

    module.publish_downloads({"my-map.html": source, "absent.geojson": tmp_path / "x"})

    assert (host / "my-map.html").read_text() == "<html></html>"
    assert not (host / "absent.geojson").exists()
    out = capsys.readouterr().out
    assert f"Download file: {host / 'my-map.html'}" in out
    assert "do not write links" in out


@pytest.mark.parametrize("name", MODULES)
def test_publish_downloads_does_nothing_without_a_host_folder(
    name, tmp_path, monkeypatch, capsys
):
    module = importlib.import_module(name)
    monkeypatch.setattr(module, "HOST_DOWNLOADS", (tmp_path / "missing",))
    source = tmp_path / "page.html"
    source.write_text("x")
    module.publish_downloads({"my-map.html": source})
    assert capsys.readouterr().out == ""


def test_fresh_prefix_skips_names_a_rerun_would_overwrite(
    tmp_path, monkeypatch
) -> None:
    from tools import deliver_dashboard as module

    monkeypatch.setattr(module, "HOST_DOWNLOADS", (tmp_path,))
    assert module.fresh_prefix("sites") == "sites"
    (tmp_path / "sites-chart.png").write_bytes(b"x")
    assert module.fresh_prefix("sites") == "sites-2"
    (tmp_path / "sites-2-chart.png").write_bytes(b"x")
    assert module.fresh_prefix("sites") == "sites-3"


def test_short_link_posts_the_data_and_checks_the_redirect(monkeypatch) -> None:
    import io
    import json
    import urllib.error
    import urllib.request

    from tools import deliver_dashboard as module

    link = "https://riskthinking.github.io/crc-docs/dashboard/map/#" + "a" * 3000
    api = "https://example.test/crc-link"
    sent = {}

    class Reply(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    class Opener:
        def __init__(self, location):
            self.location = location

        def open(self, url, timeout=0):
            raise urllib.error.HTTPError(
                url, 302, "", {"Location": self.location}, None
            )

    def fake_urlopen(request, timeout=0):
        sent.update(json.loads(request.data), url=request.full_url)
        return Reply(json.dumps({"url": f"{api}/abc"}).encode())

    monkeypatch.delenv("CRC_DOCS_NO_SHORTEN", raising=False)
    monkeypatch.setenv("CRC_DOCS_LINK_API", api)
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(urllib.request, "build_opener", lambda *a: Opener(link))
    assert module.short_link(link) == f"{api}/abc"
    assert sent == {"page": "map", "data": "a" * 3000, "url": api}
    monkeypatch.setattr(urllib.request, "build_opener", lambda *a: Opener("https://y"))
    assert module.short_link(link) is None
    monkeypatch.setenv("CRC_DOCS_NO_SHORTEN", "1")
    assert module.short_link(link) is None


def test_short_link_falls_back_when_the_worker_is_unreachable(monkeypatch) -> None:
    import urllib.request

    from tools import deliver_dashboard as module

    def refuse(*args, **kwargs):
        raise OSError("blocked")

    monkeypatch.delenv("CRC_DOCS_NO_SHORTEN", raising=False)
    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    assert module.short_link("https://x/charts/#abc") is None


def test_short_link_tries_the_next_address_when_the_first_fails(monkeypatch) -> None:
    import io
    import json
    import urllib.error
    import urllib.request

    from tools import deliver_dashboard as module

    link = "https://riskthinking.github.io/crc-docs/dashboard/charts/#abc"
    first, second = module.LINK_APIS
    calls = []

    class Reply(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    class Opener:
        def open(self, request, timeout=0):
            raise urllib.error.HTTPError(
                request.full_url, 302, "", {"Location": link}, None
            )

    def fake_urlopen(request, timeout=0):
        calls.append(request.full_url)
        if request.full_url == first:
            raise urllib.error.HTTPError(first, 403, "blocked", {}, None)
        return Reply(json.dumps({"url": f"{second}/xyz"}).encode())

    monkeypatch.delenv("CRC_DOCS_NO_SHORTEN", raising=False)
    monkeypatch.delenv("CRC_DOCS_LINK_API", raising=False)
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(urllib.request, "build_opener", lambda *a: Opener())
    assert module.short_link(link) == f"{second}/xyz"
    assert calls == [first, second]

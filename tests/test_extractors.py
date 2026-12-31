"""Unit tests for cursor pagination and API guard rails."""

from __future__ import annotations

import pytest

from pipeline.api_client import ApiError, PremierlyticsClient
from pipeline.extractors import extract_fixtures, extract_player_stats
from tests.fakes import ScriptedClient, fixture_row, fixtures_payload


class _FakeResponse:
    def __init__(self, status_code: int, payload: dict, text: str = ""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self):
        return self._payload


class _FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.responses.pop(0)


def test_api_client_retries_retryable_errors_then_succeeds():
    session = _FakeSession(
        [
            _FakeResponse(503, {}, "unavailable"),
            _FakeResponse(200, {"data": [], "pagination": {"has_more": False}}),
        ]
    )
    client = PremierlyticsClient(
        "test-key",
        "https://example.test/v1",
        max_retries=2,
        session=session,
        sleep=lambda _: None,
    )
    payload = client.get("/fixtures", {"limit": 1})
    assert payload["data"] == []
    assert len(session.calls) == 2


def test_api_client_does_not_retry_non_retryable_errors():
    session = _FakeSession([_FakeResponse(401, {}, "unauthorized")])
    client = PremierlyticsClient(
        "test-key",
        "https://example.test/v1",
        max_retries=3,
        session=session,
        sleep=lambda _: None,
    )
    with pytest.raises(ApiError, match="HTTP 401"):
        client.get("/fixtures")
    assert len(session.calls) == 1


def test_fixtures_pagination_follows_cursor_until_last_page():
    client = ScriptedClient(
        [
            fixtures_payload([fixture_row("f1")], has_more=True, next_cursor="c2"),
            fixtures_payload([fixture_row("f2")], has_more=False),
        ]
    )
    result = extract_fixtures(client, "csn_test", page_limit=1)

    assert [row["id"] for row in result["data"]] == ["f1", "f2"]
    assert result["pagination"]["pages"] == 2
    assert client.calls[0] == (
        "/fixtures",
        {"competition_season_id": "csn_test", "limit": 1},
    )
    assert client.calls[1] == (
        "/fixtures",
        {"competition_season_id": "csn_test", "limit": 1, "cursor": "c2"},
    )


def test_fixtures_pagination_rejects_repeated_cursor():
    client = ScriptedClient(
        [
            fixtures_payload([fixture_row("f1")], has_more=True, next_cursor="c2"),
            fixtures_payload([fixture_row("f2")], has_more=True, next_cursor="c2"),
        ]
    )
    with pytest.raises(ApiError, match="repeated cursor"):
        extract_fixtures(client, "csn_test", page_limit=1)


def test_player_pagination_rejects_repeated_cursor():
    client = ScriptedClient(
        [
            {
                "data": [{"player": {"id": "p1"}}],
                "pagination": {"has_more": True, "next_cursor": "same"},
            },
            {
                "data": [{"player": {"id": "p2"}}],
                "pagination": {"has_more": True, "next_cursor": "same"},
            },
        ]
    )
    with pytest.raises(ApiError, match="repeated cursor"):
        extract_player_stats(client, "csn_test")

"""Unit tests for cursor pagination and API guard rails."""

from __future__ import annotations

import pytest

from pipeline.api_client import ApiError, PremierlyticsClient
from pipeline.extractors import (
    extract_fixtures,
    extract_player_stats,
    payload_pagination,
)
from tests.fakes import (
    ScriptedClient,
    fixture_row,
    fixtures_payload,
    player_stats_payload,
    player_stats_row,
)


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


def test_player_pagination_follows_cursor_until_last_page():
    client = ScriptedClient(
        [
            {
                "data": [player_stats_row("p1")],
                "pagination": {"has_more": True, "next_cursor": "p2"},
                "meta": {"season_id": "csn_test"},
            },
            {
                "data": [player_stats_row("p2")],
                "pagination": {"has_more": False, "next_cursor": None},
                "meta": {"season_id": "csn_test"},
            },
        ]
    )
    result = extract_player_stats(client, "csn_test", page_limit=1)

    assert [row["player"]["id"] for row in result["data"]] == ["p1", "p2"]
    assert result["pagination"]["pages"] == 2
    assert result["pagination"]["has_more"] is False
    assert result["pagination"]["next_cursor"] is None
    assert payload_pagination("players", result)["complete"] is True
    assert client.calls[1][1]["cursor"] == "p2"


def test_pagination_rejects_missing_cursor_and_missing_pagination():
    fixtures = ScriptedClient(
        [fixtures_payload([fixture_row("f1")], has_more=True, next_cursor=None)]
    )
    with pytest.raises(ApiError, match="without a cursor"):
        extract_fixtures(fixtures, "csn_test")

    players = ScriptedClient(
        [{"data": [player_stats_row("p1")], "pagination": {"has_more": True}}]
    )
    with pytest.raises(ApiError, match="without a cursor"):
        extract_player_stats(players, "csn_test")

    missing = ScriptedClient([{"data": [fixture_row("f1")]}])
    with pytest.raises(ApiError, match="missing or invalid 'pagination'"):
        extract_fixtures(missing, "csn_test")


def test_pagination_rejects_cycle_and_invalid_has_more_flag():
    cycle = ScriptedClient(
        [
            fixtures_payload([fixture_row("f1")], has_more=True, next_cursor="c2"),
            fixtures_payload([fixture_row("f2")], has_more=True, next_cursor="c3"),
            fixtures_payload([fixture_row("f3")], has_more=True, next_cursor="c2"),
        ]
    )
    with pytest.raises(ApiError, match="repeated cursor"):
        extract_fixtures(cycle, "csn_test")

    malformed = ScriptedClient(
        [
            {
                "data": [player_stats_row("p1")],
                "pagination": {"has_more": "yes", "next_cursor": "c2"},
            }
        ]
    )
    with pytest.raises(ApiError, match="invalid 'has_more'"):
        extract_player_stats(malformed, "csn_test")


def test_payload_pagination_requires_finished_final_page():
    assert payload_pagination(
        "fixtures", fixtures_payload([fixture_row("f1")])
    )["complete"] is True
    assert payload_pagination(
        "fixtures",
        fixtures_payload([fixture_row("f1")], has_more=True, next_cursor="c2"),
    )["complete"] is False
    assert payload_pagination("players", player_stats_payload([]))["complete"] is True
    assert payload_pagination("players", {"data": []})["complete"] is False

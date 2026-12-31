"""Small resilient HTTP client for the Premierlytics API."""

from __future__ import annotations

import time
from typing import Any

import requests


class ApiError(RuntimeError):
    """Raised when the upstream data provider cannot be read safely."""


class PremierlyticsClient:
    RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

    def __init__(
        self,
        api_key: str,
        base_url: str,
        *,
        timeout: float = 30.0,
        max_retries: int = 3,
        session: requests.Session | None = None,
        sleep=time.sleep,
    ) -> None:
        if not api_key:
            raise ApiError("PREMIERLYTICS_API_KEY is not configured")
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max(1, max_retries)
        self.session = session or requests.Session()
        self._sleep = sleep

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{self.base_url}/{path.lstrip('/')}"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        last_error: Exception | None = None

        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.session.get(
                    url,
                    headers=headers,
                    params=params,
                    timeout=self.timeout,
                )
            except requests.RequestException as exc:
                last_error = exc
                if attempt < self.max_retries:
                    self._sleep(min(2 ** (attempt - 1), 8))
                    continue
                raise ApiError(f"GET {path} failed after {attempt} attempts: {exc}") from exc

            if response.status_code == 200:
                try:
                    payload = response.json()
                except ValueError as exc:
                    raise ApiError(f"GET {path} returned invalid JSON") from exc
                if not isinstance(payload, dict):
                    raise ApiError(f"GET {path} returned an unexpected JSON shape")
                return payload

            if response.status_code in self.RETRYABLE_STATUS_CODES and attempt < self.max_retries:
                self._sleep(min(2 ** (attempt - 1), 8))
                continue

            excerpt = response.text[:300].replace("\n", " ")
            raise ApiError(
                f"GET {path} returned HTTP {response.status_code}: {excerpt}"
            )

        raise ApiError(f"GET {path} failed: {last_error}")

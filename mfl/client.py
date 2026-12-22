"""One shared, rate-limit-safe client for api.playmfl.com.

Replaces the near-identical request helpers copied across grower-or-shower,
mfl-management-hub, mfl-live-scores, mfl-agency-development and
Club-Development. It only uses routes those projects already call.

Rules it enforces for every caller:
* Public data is requested without credentials first. The refresh token is
  only exchanged when MFL answers 401, and only once per client.
* A 429 or a security-service 403 stops the run (``MFLError.stop``) instead of
  retrying, so a scheduled job can never cause a retry storm.
* Requests are spaced by ``min_interval`` seconds.
* Errors never contain tokens or response bodies.
"""
from __future__ import annotations

import os
import time
from typing import Any, Iterable

import requests

API = "https://api.playmfl.com"
BROWSER_HEADERS = {
    "Accept": "application/json",
    "Origin": "https://app.playmfl.com",
    "Referer": "https://app.playmfl.com/",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36"
    ),
}
LIST_KEYS = ("data", "items", "results", "players", "clubs", "matches",
             "competitions", "playerCompetitions", "listings", "events", "history")
OBJECT_KEYS = ("data", "player", "club", "match", "item")


class MFLError(RuntimeError):
    """A safe-to-display MFL failure.

    ``stop`` means the caller should end the whole run (rate limit, block or
    rejected credentials). ``retry_after`` is the suggested wait in seconds.
    """

    def __init__(self, message: str, status: int | None = None,
                 stop: bool = False, retry_after: int | None = None):
        super().__init__(message)
        self.status = status
        self.stop = stop
        self.retry_after = retry_after


def unwrap_object(payload: Any) -> Any:
    """Follow MFL's ``{"data": {"player": {...}}}`` style wrappers."""
    for _ in range(4):
        if not isinstance(payload, dict):
            break
        child = next((payload[k] for k in OBJECT_KEYS if isinstance(payload.get(k), dict)), None)
        if child is None:
            break
        payload = child
    return payload


def unwrap_list(payload: Any, keys: Iterable[str] = LIST_KEYS) -> list:
    """Return the first list found under common MFL wrapper keys, else ``[]``."""
    keys = tuple(keys)
    for _ in range(4):
        if isinstance(payload, list):
            return payload
        if not isinstance(payload, dict):
            break
        payload = next((payload[k] for k in keys if k in payload), None)
    return []


class MFLClient:
    def __init__(self, refresh_token: str | None = None, *, base: str = API,
                 timeout: tuple[float, float] = (6, 20), min_interval: float = 0.6,
                 session: requests.Session | None = None,
                 headers: dict | None = None, sleep=time.sleep, clock=time.monotonic):
        self.refresh_token = (refresh_token or "").strip() or None
        self.base = base.rstrip("/")
        self.timeout = timeout
        self.min_interval = max(0.0, float(min_interval))
        self.session = session or requests.Session()
        self.headers = dict(BROWSER_HEADERS if headers is None else headers)
        self.access: str | None = None
        self.rotated_refresh_token: str | None = None
        self.auth_attempted = False
        self._sleep, self._clock = sleep, clock
        self._last = None
        self.request_count = 0

    @classmethod
    def from_env(cls, **kwargs) -> "MFLClient":
        return cls(os.environ.get("MFL_REFRESH_TOKEN"), **kwargs)

    # ----------------------------------------------------------------- core
    def _pace(self) -> None:
        if self._last is not None and self.min_interval:
            wait = self.min_interval - (self._clock() - self._last)
            if wait > 0:
                self._sleep(wait)
        self._last = self._clock()

    def request(self, method: str, path: str, *, params: dict | None = None,
                json: Any = None, _retry: bool = True) -> Any:
        if not path.startswith("/"):
            path = "/" + path
        headers = dict(self.headers)
        if self.access:
            headers["Authorization"] = "Bearer " + self.access
        self._pace()
        self.request_count += 1
        try:
            r = self.session.request(method, self.base + path, params=params, json=json,
                                     headers=headers, timeout=self.timeout)
        except requests.RequestException:
            raise MFLError("MFL could not be reached.") from None

        if r.status_code == 429:
            try:
                wait = max(30, int(r.headers.get("Retry-After", 180)))
            except (TypeError, ValueError):
                wait = 180
            raise MFLError("MFL asked us to slow down.", 429, stop=True, retry_after=wait)
        if r.status_code == 403 and "text/html" in (r.headers.get("content-type") or ""):
            raise MFLError("MFL's security service blocked this request.", 403, stop=True)
        if (r.status_code == 401 and _retry and self.refresh_token
                and not self.auth_attempted and path != "/auth/refresh"):
            self.authenticate()
            return self.request(method, path, params=params, json=json, _retry=False)
        if not r.ok:
            raise MFLError(f"MFL returned HTTP {r.status_code} for {path}.", r.status_code,
                           stop=r.status_code in (401, 403))
        if r.status_code == 204 or not r.content:
            return None
        try:
            return r.json()
        except ValueError:
            raise MFLError("MFL returned an unexpected response format.", r.status_code) from None

    def authenticate(self) -> str:
        """Exchange the refresh token for an access token (once per client)."""
        if not self.refresh_token:
            raise MFLError("No MFL refresh token is configured.", stop=True)
        self.auth_attempted = True
        d = self.request("POST", "/auth/refresh", json={"refreshToken": self.refresh_token},
                         _retry=False) or {}
        inner = d.get("data") if isinstance(d.get("data"), dict) else {}
        access = d.get("access") or d.get("accessToken") or inner.get("access") or inner.get("accessToken")
        if isinstance(access, dict):
            access = access.get("token")
        if not access:
            raise MFLError("MFL sign-in returned no access token.", stop=True)
        refresh = d.get("refresh") or inner.get("refresh")
        if isinstance(refresh, dict):
            refresh = refresh.get("token")
        if refresh and refresh != self.refresh_token:
            # Callers that persist secrets may store this; it is never logged.
            self.rotated_refresh_token = refresh
        self.access = access
        return access

    def get(self, path: str, **params) -> Any:
        return self.request("GET", path, params={k: v for k, v in params.items() if v is not None} or None)

    # ------------------------------------------------- routes already in use
    def player(self, player_id: int) -> dict:
        return unwrap_object(self.get(f"/players/{int(player_id)}"))

    def player_competitions(self, player_id: int) -> list:
        return unwrap_list(self.get(f"/players/{int(player_id)}/competitions"))

    def player_history(self, player_id: int) -> list:
        return unwrap_list(self.get(f"/players/{int(player_id)}/experiences/history"))

    def clubs_for_wallet(self, wallet: str, staff_contracts: bool = False) -> list:
        return unwrap_list(self.get("/clubs", walletAddress=wallet,
                                    withStaffContracts="true" if staff_contracts else None))

    def match(self, match_id: int) -> dict:
        return unwrap_object(self.get(f"/matches/{int(match_id)}"))

    def match_feed(self, **filters) -> list:
        return unwrap_list(self.get("/matches/feed", **filters))

    def competitions(self, **filters) -> list:
        return unwrap_list(self.get("/competitions", **filters))

    def listings_feed(self, **filters) -> list:
        return unwrap_list(self.get("/listings/feed", **filters))

"""A small, polite client for the public Fantasy Premier League API."""

import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://fantasy.premierleague.com/api"
USER_AGENT = "fpl-pipeline (personal, non-commercial; github.com/TundeRockson/fpl-pipeline)"


class FPLClient:
    def __init__(self, pause_seconds=1.0, timeout=30):
        self.pause_seconds = pause_seconds
        self.timeout = timeout
        self._last_call = 0.0

        retry = Retry(
            total=5,
            backoff_factor=2,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET",),
            respect_retry_after_header=True,
        )
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.session.mount("https://", HTTPAdapter(max_retries=retry))

    def get(self, path):
        # one request at a time, with a pause between them
        wait = self.pause_seconds - (time.monotonic() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        response = self.session.get(f"{BASE_URL}/{path.strip('/')}/", timeout=self.timeout)
        self._last_call = time.monotonic()
        response.raise_for_status()
        return response.json()

    def bootstrap(self):
        return self.get("bootstrap-static")

    def fixtures(self):
        return self.get("fixtures")

    def gameweek_live(self, gameweek):
        return self.get(f"event/{gameweek}/live")

"""
EXTRACT step.

Pulls raw data from the public API and saves it untouched (as JSON/CSV)
into the data/ folder. Keep this step "dumb": just fetch and store.
Cleaning happens later, in transform/.

PHASE 1 — you can write this now, with what you already know.
"""

import requests
from config import config


def fetch_raw():
    """
    Call the API and return the raw response data.

    TODO (Phase 1):
    - Build the request URL from config.API_BASE_URL (+ endpoint, params).
    - Add the API key (header or query param — check the API docs).
    - response = requests.get(...); response.raise_for_status()
    - return response.json()
    """
    # TODO: implement
    raise NotImplementedError


def save_raw(data, path="data/raw.json"):
    """
    Save the raw data to disk so the extract step is reproducible.

    TODO (Phase 1):
    - Write `data` to `path` (json.dump for JSON).
    - Consider adding a timestamp to the filename for history.
    """
    # TODO: implement
    raise NotImplementedError


if __name__ == "__main__":
    raw = fetch_raw()
    save_raw(raw)
    print("Raw data fetched and saved.")

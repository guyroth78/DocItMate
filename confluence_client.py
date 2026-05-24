import base64
import json
from pathlib import Path
import requests

CACHE_PATH = Path(__file__).parent / "cache" / "page_ids.json"


def _auth_header(username: str, api_token: str) -> dict:
    token = base64.b64encode(f"{username}:{api_token}".encode()).decode()
    return {"Authorization": f"Basic {token}", "Content-Type": "application/json"}


def _load_cache() -> dict:
    if CACHE_PATH.exists():
        with open(CACHE_PATH) as f:
            return json.load(f)
    return {}


def _save_cache(cache: dict):
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE_PATH, "w") as f:
        json.dump(cache, f, indent=2)


def get_space_id(base_url: str, space_key: str, headers: dict) -> str:
    cache = _load_cache()
    cache_key = f"space:{space_key}"
    if cache_key in cache:
        return cache[cache_key]

    resp = requests.get(
        f"{base_url}/api/v2/spaces",
        headers=headers,
        params={"keys": space_key},
        timeout=15,
    )
    resp.raise_for_status()
    results = resp.json().get("results", [])
    if not results:
        raise ValueError(f"Space '{space_key}' not found in Confluence")
    space_id = results[0]["id"]

    cache[cache_key] = space_id
    _save_cache(cache)
    return space_id


def get_or_create_page(
    base_url: str,
    headers: dict,
    space_id: str,
    parent_page_id: str,
    title: str,
    cache_key: str,
) -> tuple[str, int, str]:
    """Returns (page_id, version_number, current_body)."""
    cache = _load_cache()

    if cache_key in cache:
        page_id = cache[cache_key]["id"]
        resp = requests.get(
            f"{base_url}/api/v2/pages/{page_id}",
            headers=headers,
            params={"body-format": "storage"},
            timeout=15,
        )
        if resp.status_code == 200:
            data = resp.json()
            version = data["version"]["number"]
            body = data.get("body", {}).get("storage", {}).get("value", "")
            cache[cache_key]["version"] = version
            _save_cache(cache)
            return page_id, version, body
        # Page was deleted — fall through to create
        del cache[cache_key]
        _save_cache(cache)

    # Search for existing page by title under parent
    resp = requests.get(
        f"{base_url}/api/v2/pages",
        headers=headers,
        params={
            "title": title,
            "space-id": space_id,
            "ancestor-id": parent_page_id,
            "body-format": "storage",
        },
        timeout=15,
    )
    resp.raise_for_status()
    results = resp.json().get("results", [])

    if results:
        page = results[0]
        page_id = page["id"]
        version = page["version"]["number"]
        body = page.get("body", {}).get("storage", {}).get("value", "")
    else:
        # Create new page
        payload = {
            "spaceId": space_id,
            "status": "current",
            "title": title,
            "parentId": parent_page_id,
            "body": {
                "representation": "storage",
                "value": "<p><em>Initializing documentation...</em></p>",
            },
        }
        resp = requests.post(
            f"{base_url}/api/v2/pages",
            headers=headers,
            json=payload,
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        page_id = data["id"]
        version = data["version"]["number"]
        body = ""

    cache[cache_key] = {"id": page_id, "version": version}
    _save_cache(cache)
    return page_id, version, body


def update_page(
    base_url: str,
    headers: dict,
    page_id: str,
    title: str,
    version: int,
    new_body: str,
    cache_key: str,
):
    payload = {
        "id": page_id,
        "status": "current",
        "title": title,
        "version": {"number": version + 1},
        "body": {
            "representation": "storage",
            "value": new_body,
        },
    }
    resp = requests.put(
        f"{base_url}/api/v2/pages/{page_id}",
        headers=headers,
        json=payload,
        timeout=30,
    )
    resp.raise_for_status()

    cache = _load_cache()
    if cache_key in cache:
        cache[cache_key]["version"] = version + 1
        _save_cache(cache)


def build_headers(username: str, api_token: str) -> dict:
    return _auth_header(username, api_token)

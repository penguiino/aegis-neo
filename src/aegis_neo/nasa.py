import httpx


BASE_URL = "https://api.nasa.gov/neo/rest/v1"


def get_feed(api_key: str, start_date: str, end_date: str) -> dict:
    url = f"{BASE_URL}/feed"

    params = {
        "start_date": start_date,
        "end_date": end_date,
        "api_key": api_key,
    }

    response = httpx.get(url, params=params, timeout=30.0)
    response.raise_for_status()

    return response.json()

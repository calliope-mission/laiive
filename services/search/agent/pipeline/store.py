"""Supabase access for the pipeline's tables and the flyer bucket.

Plain PostgREST and Storage over httpx with the service role, the shape of
reports.py and learning.py. Every table here has RLS on and no user policy, so
this process is the only writer. Tests patch `_http` (tests/conftest.py).
"""

import httpx

from config import settings

_http = httpx.Client(timeout=20.0)


class StoreError(RuntimeError):
    """Supabase refused or failed."""


def _rest(table: str) -> str:
    return f"{settings.supabase_url.rstrip('/')}/rest/v1/{table}"


def _headers(**extra: str) -> dict[str, str]:
    key = settings.supabase_service_role_key
    return {"apikey": key, "Authorization": f"Bearer {key}", **extra}


def get(table: str, params: dict) -> list[dict]:
    response = _http.get(_rest(table), headers=_headers(), params=params)
    if response.status_code != 200:
        raise StoreError(f"Could not read {table} ({response.status_code})")
    return response.json()


def insert(table: str, row: dict) -> dict:
    """One row in, the stored row (with its defaults) back."""
    response = _http.post(
        _rest(table), headers=_headers(Prefer="return=representation"), json=row
    )
    if response.status_code != 201:
        raise StoreError(
            f"Could not insert into {table} ({response.status_code}): "
            f"{response.text[:200]}"
        )
    return response.json()[0]


def upsert(table: str, rows: list[dict]) -> None:
    """Insert or update by primary key; only the columns given are touched."""
    if not rows:
        return
    response = _http.post(
        _rest(table),
        headers=_headers(
            **{
                "Content-Type": "application/json",
                "Prefer": "resolution=merge-duplicates,return=minimal",
            }
        ),
        json=rows,
    )
    if response.status_code not in (200, 201, 204):
        raise StoreError(
            f"Could not write {table} ({response.status_code}): {response.text[:200]}"
        )


def patch(table: str, params: dict, values: dict) -> list[dict]:
    """Update the rows the filter selects; the updated rows back, so a
    compare-and-set reads an empty list when it lost."""
    response = _http.patch(
        _rest(table),
        headers=_headers(Prefer="return=representation"),
        params=params,
        json=values,
    )
    if response.status_code != 200:
        raise StoreError(f"Could not update {table} ({response.status_code})")
    return response.json()


def upload(bucket: str, path: str, data: bytes, content_type: str) -> None:
    """One object into a Storage bucket; a second upload of the same path replaces it."""
    response = _http.post(
        f"{settings.supabase_url.rstrip('/')}/storage/v1/object/{bucket}/{path}",
        headers=_headers(**{"Content-Type": content_type, "x-upsert": "true"}),
        content=data,
        timeout=60.0,
    )
    if response.status_code not in (200, 201):
        raise StoreError(
            f"Could not upload {path} to {bucket} ({response.status_code}): "
            f"{response.text[:200]}"
        )


def public_url(bucket: str, path: str) -> str:
    return (
        f"{settings.supabase_url.rstrip('/')}/storage/v1/object/public/{bucket}/{path}"
    )

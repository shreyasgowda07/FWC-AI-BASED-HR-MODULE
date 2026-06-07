"""HTTP helpers for automated tests."""

from __future__ import annotations

import re


def extract_csrf(html: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    if not match:
        raise ValueError("csrf_token not found in HTML")
    return match.group(1)


async def fetch_csrf(client, path: str = "/") -> str:
    response = await client.get(path)
    return extract_csrf(response.text)

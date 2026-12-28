import asyncio

import httpx
import pytest

from .quote import api


@pytest.mark.parametrize(
    ("weight", "expected"), [(500, 0), (501, 450)], ids=["boundary", "above"]
)
def test_quote(weight, expected, record_property):
    async def check():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=api), base_url="http://test"
        ) as client:
            response = await client.get("/quote", params={"grams": weight})
            record_property(
                "route", f"{response.request.method} {response.request.url.path}"
            )
            assert response.status_code == 200
            assert response.json()["cents"] == expected

    asyncio.run(check())

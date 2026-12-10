import httpx
import pytest
import respx
import asyncio

from app.services.batch_checker import check_urls


@pytest.mark.anyio
@respx.mock
async def test_check_urls_returns_results_in_input_order(monkeypatch):
    sem = asyncio.Semaphore(10)
    urls = [
        "https://example.com",
        "https://example2.com",
    ]
    resolved_ips = {
        urls[0]: ["93.184.216.34"],
        urls[1]: ["93.184.216.35"],
    }
    monkeypatch.setattr("app.services.checker.resolve_allowed_ips", resolved_ips.__getitem__)
    respx.get("https://93.184.216.34").mock(
        return_value=httpx.Response(200)
    )
    respx.get("https://93.184.216.35").mock(
        return_value=httpx.Response(500)
    )

    results = await check_urls(urls, sem)

    assert len(results) == 2

    assert results[0]["status"] == "UP"
    assert results[0]["http_status_code"] == 200

    assert results[1]["status"] == "DOWN"
    assert results[1]["http_status_code"] == 500

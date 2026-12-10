import socket
from unittest.mock import Mock

import httpx
import pytest
import respx

from app.services import checker
from app.services.checker import check_url


MONITOR_URL = "https://example.com:8443/status"
CHECK_IP = "93.184.216.34"
CHECK_URL = f"https://{CHECK_IP}:8443/status"


@pytest.fixture
def mock_dns(monkeypatch):
    def set_addresses(*ips):
        resolver = Mock(return_value=[
            (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (ip, 443))
            for ip in ips
        ])
        monkeypatch.setattr(checker.socket, "getaddrinfo", resolver)
        return resolver

    return set_addresses


@pytest.mark.anyio
@respx.mock
async def test_check_url_returns_up_for_successful_response(mock_dns):
    resolver = mock_dns(CHECK_IP)
    route = respx.get(CHECK_URL).mock(
        return_value=httpx.Response(200)
    )

    result = await check_url(MONITOR_URL)

    assert result["status"] == "UP"
    assert result["http_status_code"] == 200
    assert result["error_type"] is None
    assert resolver.call_count == 1
    assert route.call_count == 1
    assert route.calls.last.request.headers["Host"] == "example.com:8443"
    assert route.calls.last.request.extensions["sni_hostname"] == "example.com"


@pytest.mark.anyio
@respx.mock
async def test_check_url_returns_timeout_when_request_times_out(mock_dns):
    mock_dns(CHECK_IP)
    respx.get(CHECK_URL).mock(
        side_effect=httpx.TimeoutException("Request timed out")
    )

    result = await check_url(MONITOR_URL)

    assert result["status"] == "DOWN"
    assert result["http_status_code"] is None
    assert result["error_type"] == "TIMEOUT"


@pytest.mark.anyio
@respx.mock
async def test_check_url_returns_connection_error_when_connection_fails(mock_dns):
    mock_dns(CHECK_IP)
    respx.get(CHECK_URL).mock(
        side_effect=httpx.ConnectError("Connection failed")
    )

    result = await check_url(MONITOR_URL)

    assert result["status"] == "DOWN"
    assert result["http_status_code"] is None
    assert result["error_type"] == "CONNECTION_ERROR"


@pytest.mark.anyio
@respx.mock
async def test_check_url_returns_down_for_server_error(mock_dns):
    mock_dns(CHECK_IP)
    respx.get(CHECK_URL).mock(
        return_value=httpx.Response(500)
    )

    result = await check_url(MONITOR_URL)

    assert result["status"] == "DOWN"
    assert result["http_status_code"] == 500
    assert result["error_type"] is None


@pytest.mark.anyio
async def test_check_url_does_not_send_request_if_any_address_is_blocked(mock_dns, monkeypatch):
    mock_dns(CHECK_IP, "127.0.0.1")
    client = Mock()
    monkeypatch.setattr(checker.httpx, "AsyncClient", client)

    result = await check_url(MONITOR_URL)

    assert result["status"] == "DOWN"
    assert result["http_status_code"] is None
    assert result["error_type"] == "REQUEST_ERROR"
    client.assert_not_called()

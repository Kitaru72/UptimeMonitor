from time import perf_counter
from ipaddress import ip_address
from urllib.parse import urlsplit
from starlette.concurrency import run_in_threadpool

import socket
import httpx
import asyncio


async def check_url(url: str) -> dict:
    started_at = perf_counter()
    try:
        async with asyncio.timeout(10):
            ips = await run_in_threadpool(resolve_allowed_ips, url)
            if not ips:
                return {
                        "status": "DOWN",
                        "http_status_code": None,
                        "error_type": "REQUEST_ERROR",
                        "duration_ms": round((perf_counter() - started_at) * 1000),
                    }

            async with httpx.AsyncClient(
                timeout=5.0,
                follow_redirects=False,
                trust_env=False,
            ) as client:
                if ips:
                    original_url = httpx.URL(url)
                    status = "DOWN"
                    http_status_code = None
                    for ip in ips[:3]:
                        try:
                            url_with_ip = original_url.copy_with(host=ip)
                            response = await client.get(
                                url_with_ip,
                                headers={"Host": original_url.netloc.decode("ascii")},
                                extensions={"sni_hostname": original_url.raw_host.decode("ascii")},
                            )

                            http_status_code = response.status_code
                            error_type = None
                            if 200 <= http_status_code < 400:
                                status = "UP"
                            else:
                                status = "DOWN"
                            break

                        except httpx.ConnectTimeout:
                            error_type = "TIMEOUT"
                            continue

                        except httpx.TimeoutException:
                            error_type = "TIMEOUT"
                            break

                        except httpx.ConnectError:
                            error_type = "CONNECTION_ERROR"
                            continue

                        except httpx.RequestError:
                            error_type = "REQUEST_ERROR"
                            break
    except TimeoutError:
        status="DOWN"
        http_status_code=None
        error_type="TIMEOUT"

    duration_ms = round((perf_counter() - started_at) * 1000)

    return {
        "status": status,
        "http_status_code": http_status_code,
        "error_type": error_type,
        "duration_ms": duration_ms,
    }


def is_allowed_ip(value: str) -> bool:
    try:
        ip = ip_address(value)
        return ip.is_global and not ip.is_multicast and not ip.is_reserved
    except ValueError:
        return False


def resolve_allowed_ips(value: str) -> list[str]:
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
    except ValueError:
        return []

    if parsed.scheme not in {"https", "http"} or host is None:
        return []

    try:
        ip_address(host)
        return [host] if is_allowed_ip(host) else []
    except ValueError:
        try:
            records = socket.getaddrinfo(host, port=443, type=socket.SOCK_STREAM)
        except socket.gaierror:
            return []
        
        if not records:
            return []
        
        ip_addresses = []
        for family, socktype, proto, cannoname, sockadr in records:
            ip_addresses.append(sockadr[0])

        ips = []

        for ip in ip_addresses:
            if not is_allowed_ip(ip):
                return []
            ips.append(ip)
        return ips
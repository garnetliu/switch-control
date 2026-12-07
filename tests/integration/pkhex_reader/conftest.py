"""PKHeX 服务（docker/pkhex-reader）接口测试的服务地址。

地址默认 http://127.0.0.1:8787，可以用环境变量 PKHEX_API_URL 换。
服务刚起来时可能还没开始监听，最多等 WAIT_SECONDS 秒；还连不上，这个目录的测试全部跳过。
"""

import os
import socket
import time
import urllib.parse

import pytest

DEFAULT_URL = "http://127.0.0.1:8787"
WAIT_SECONDS = 10.0


def _reachable(url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    try:
        with socket.create_connection((parts.hostname, parts.port or 80), timeout=1.0):
            return True
    except OSError:
        return False


@pytest.fixture(scope="session")
def pkhex_url() -> str:
    url = os.environ.get("PKHEX_API_URL", DEFAULT_URL).rstrip("/")
    deadline = time.monotonic() + WAIT_SECONDS
    while not _reachable(url):
        if time.monotonic() >= deadline:
            pytest.skip(f"连不上 PKHeX 服务 {url}，先 make test-integration 或者自己起容器")
        time.sleep(0.5)
    return url

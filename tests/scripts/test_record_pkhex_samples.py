"""scripts/record_pkhex_samples.py：请求 PKHeX 服务生成样本。

脚本不在包里，用文件路径加载。不连真的 PKHeX 服务：本机起一个标准库的假 HTTP 服务。
"""

import importlib.util
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "record_pkhex_samples.py"


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("record_pkhex_samples_under_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def script() -> ModuleType:
    return load_script()


class NotFoundHandler(BaseHTTPRequestHandler):
    """所有 POST 都回 404，响应体是空的，和旧镜像上没有这个接口时一样。"""

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        return None


@pytest.fixture
def not_found_url(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """本机假服务的地址。清掉代理环境变量，请求不经过 shell 里设的代理。"""
    for name in (
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
    ):
        monkeypatch.delenv(name, raising=False)
    server = HTTPServer(("127.0.0.1", 0), NotFoundHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_post_raises_not_json_error_with_status_when_error_body_is_not_json(
    script: ModuleType, not_found_url: str
) -> None:
    """接口回 404、响应体是空的（比如对着还没重建的旧镜像跑）：post 抛 NotJsonError，报错里有状态码。"""
    with pytest.raises(script.NotJsonError, match="404"):
        script.post(not_found_url, "/api/v1/pokemon/parse_old", {"format": "pk9", "records": []})

"""scripts/check_pkhex_api.py：逐条请求 PKHeX 服务的固定接口，和 samples.json 里的标准答案比。

脚本不在包里，用文件路径加载。不连真的 PKHeX 服务：本机起一个标准库的假 HTTP 服务；
SAMPLES_PATH 指到临时目录里的样本文件，不读仓库里的 samples.json。
"""

import importlib.util
import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_pkhex_api.py"

MISSING_SAMPLE_NAME = "pokemon/parse 指向不存在的接口"


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_pkhex_api_under_test", SCRIPT)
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


def write_samples(path: Path) -> None:
    samples = [
        {
            "name": MISSING_SAMPLE_NAME,
            "path": "/api/v1/pokemon/parse_old",
            "request": {"format": "pk9", "records": []},
            "expected": {"pokemon": []},
        }
    ]
    path.write_text(json.dumps(samples, ensure_ascii=False), encoding="utf-8")


def test_check_reports_sample_name_and_status_when_error_body_is_not_json(
    script: ModuleType,
    not_found_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """接口回 404、响应体是空的（比如对着还没重建的旧镜像跑）：
    check 不抛异常，打印这条样本的名字和状态码，以非 0 退出。"""
    samples_path = tmp_path / "samples.json"
    write_samples(samples_path)
    monkeypatch.setattr(script, "SAMPLES_PATH", samples_path)

    code = script.check(not_found_url)

    out = capsys.readouterr().out
    assert code != 0
    assert MISSING_SAMPLE_NAME in out
    assert "404" in out

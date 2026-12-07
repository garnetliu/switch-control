"""PKHeX 服务（docker/pkhex-reader）固定接口的接口测试：samples.json 里每条样本请求一次正在运行的服务，和标准答案比。

样本由 scripts/record_pkhex_samples.py 生成，pokemon/parse 的标准答案对照 captures/ 里的真机截图填。
默认不跑，要 make test-integration（或者 uv run pytest -m integration tests/integration）。
"""

import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

pytestmark = pytest.mark.integration

SAMPLES_PATH = Path(__file__).resolve().parent / "samples.json"
SAMPLES: list[dict[str, Any]] = json.loads(SAMPLES_PATH.read_text(encoding="utf-8"))

# 服务在本机，不走 shell 里设的代理（代理连不上本机服务时回的是它自己的错误页）
NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def post(url: str, body: Any) -> Any:
    """POST JSON，返回解析后的响应；400 之类的错误响应体是 JSON 的也返回，不是 JSON 的报出状态码和响应体。"""
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with NO_PROXY_OPENER.open(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raw = error.read().decode(errors="replace")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pytest.fail(f"HTTP {error.code}，响应体不是 JSON：{raw[:200]!r}")


def diff(
    expected: Any, actual: Any, unchecked: frozenset[str] = frozenset(), path: str = ""
) -> list[str]:
    """两个 JSON 的差别，每条写明是哪个字段。

    unchecked 里的字段不比，因为这个字段没有独立的标准答案；列表的下标写成 []，例如 pokemon[].ball。
    """
    if re.sub(r"\[\d+\]", "[]", path) in unchecked:
        return []
    if isinstance(expected, dict) and isinstance(actual, dict):
        lines = []
        for key in sorted(expected.keys() | actual.keys()):
            where = f"{path}.{key}" if path else key
            if re.sub(r"\[\d+\]", "[]", where) in unchecked:
                continue
            if key not in actual:
                lines.append(f"{where}：缺少，期望 {expected[key]!r}")
            elif key not in expected:
                lines.append(f"{where}：多出来了，值是 {actual[key]!r}")
            else:
                lines.extend(diff(expected[key], actual[key], unchecked, where))
        return lines
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            return [f"{path}：长度期望 {len(expected)}，实际 {len(actual)}"]
        return [
            line
            for i, (e, a) in enumerate(zip(expected, actual))
            for line in diff(e, a, unchecked, f"{path}[{i}]")
        ]
    if expected != actual or type(expected) is not type(actual):
        return [f"{path}：期望 {expected!r}，实际 {actual!r}"]
    return []


@pytest.mark.parametrize("sample", SAMPLES, ids=[sample["name"] for sample in SAMPLES])
def test_api_returns_expected(pkhex_url: str, sample: dict[str, Any]) -> None:
    actual = post(pkhex_url + sample["path"], sample["request"])

    lines = diff(sample["expected"], actual, frozenset(sample.get("unchecked", [])))
    assert not lines, f"{sample['path']} 和标准答案不一样：\n" + "\n".join(lines)

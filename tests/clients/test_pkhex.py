"""control_switch.clients.pkhex：PKHeX API 客户端，用假的 urlopen 和 sleep，不发真实请求。"""

import email.message
import io
import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from types import TracebackType
from typing import Any, Self

import pytest

from control_switch.clients import Pkhex, PokemonRecord, SvSpecies

API_URL = "http://example.invalid"
EXECUTE_URL = f"{API_URL}/api/v1/execute"

Outcome = dict[str, Any] | BaseException


class FakeResponse:
    """能用在 with 里、能给 json.load 读的响应。"""

    def __init__(self, payload: dict[str, Any]) -> None:
        self._body = io.BytesIO(json.dumps(payload).encode())

    def read(self, size: int = -1) -> bytes:
        return self._body.read(size)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        return None


class FakeNetwork:
    """按顺序返回响应或抛异常，并记下每次的请求。"""

    def __init__(self, outcomes: list[Outcome]) -> None:
        self.outcomes = list(outcomes)
        self.requests: list[urllib.request.Request] = []
        self.sleeps: list[float] = []

    def urlopen(
        self, request: urllib.request.Request, timeout: float | None = None
    ) -> FakeResponse:
        self.requests.append(request)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return FakeResponse(outcome)

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)


def install(monkeypatch: pytest.MonkeyPatch, outcomes: list[Outcome]) -> FakeNetwork:
    network = FakeNetwork(outcomes)
    monkeypatch.setattr(urllib.request, "urlopen", network.urlopen)
    monkeypatch.setattr(time, "sleep", network.sleep)
    return network


def test_execute_returns_result_and_posts_code_and_input(monkeypatch: pytest.MonkeyPatch) -> None:
    """响应是 {"result": 1}：返回 1，请求是发往 api_url 的 POST，内容里有 code 和 input。"""
    network = install(monkeypatch, [{"result": 1}])

    result = Pkhex(API_URL).execute("return 1;", {"a": 2})

    assert result == 1
    assert len(network.requests) == 1
    request = network.requests[0]
    assert request.get_method() == "POST"
    assert request.full_url == EXECUTE_URL
    assert isinstance(request.data, bytes)
    assert json.loads(request.data) == {"code": "return 1;", "input": {"a": 2}}


def test_execute_missing_result_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    """响应里既没有 error 也没有 result：返回 None。"""
    install(monkeypatch, [{}])

    assert Pkhex(API_URL).execute("code", {}) is None


def test_execute_error_payload_raises_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """响应是 {"error": "x"}：抛 RuntimeError，报错里有 x。"""
    install(monkeypatch, [{"error": "x"}])

    with pytest.raises(RuntimeError, match="x"):
        Pkhex(API_URL).execute("code", {})


def test_execute_http_error_does_not_retry_and_includes_body(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """服务返回 HTTPError：只调一次 urlopen，抛 RuntimeError，报错里有响应内容。"""
    error = urllib.error.HTTPError(
        EXECUTE_URL,
        400,
        "Bad Request",
        email.message.Message(),
        io.BytesIO(b"compile failed: CS1002"),
    )
    network = install(monkeypatch, [error])

    with pytest.raises(RuntimeError, match="compile failed: CS1002"):
        Pkhex(API_URL).execute("code", {})

    assert len(network.requests) == 1
    assert network.sleeps == []


def test_execute_url_error_always_retries_five_times_then_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """一直抛 URLError：调 5 次 urlopen，sleep 依次 1、2、4、8，最后抛 RuntimeError，报错里有地址。"""
    network = install(monkeypatch, [urllib.error.URLError("refused") for _ in range(5)])

    with pytest.raises(RuntimeError, match=API_URL):
        Pkhex(API_URL).execute("code", {})

    assert len(network.requests) == 5
    assert network.sleeps == [1, 2, 4, 8]


def test_execute_succeeds_after_two_url_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    """前两次 URLError、第 3 次正常：返回结果，sleep 是 1、2。"""
    network = install(
        monkeypatch,
        [urllib.error.URLError("a"), urllib.error.URLError("b"), {"result": "ok"}],
    )

    assert Pkhex(API_URL).execute("code", {}) == "ok"
    assert len(network.requests) == 3
    assert network.sleeps == [1, 2]


def test_api_url_defaults_when_not_passed_even_if_env_is_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """不传 api_url：用 DEFAULT_API_URL；设置了 PKHEX_API_URL 也不用它。"""
    monkeypatch.setenv("PKHEX_API_URL", "http://env.invalid/x")
    network = install(monkeypatch, [{"result": 1}])

    Pkhex().execute("code", {})

    assert Pkhex.DEFAULT_API_URL == "http://127.0.0.1:8787"
    assert network.requests[0].full_url == "http://127.0.0.1:8787/api/v1/execute"


@pytest.mark.parametrize(
    "api_url",
    [
        "http://x:1",
        "http://x:1/",
        "http://x:1/api/v1/execute",
        "http://x:1/api/v1/execute/",
    ],
)
def test_api_url_is_normalized_to_service_root(
    monkeypatch: pytest.MonkeyPatch, api_url: str
) -> None:
    """传 http://x:1、带末尾 /、带 /api/v1/execute 的地址：请求都发往 http://x:1 下的路径。"""
    network = install(monkeypatch, [{"result": 1}])

    Pkhex(api_url).execute("code", {})

    assert network.requests[0].full_url == "http://x:1/api/v1/execute"


@pytest.mark.parametrize(
    ("call", "outcome", "path"),
    [
        (lambda p: p.parse("pk8", [b"\x01"]), {"pokemon": [{}]}, "pokemon/parse"),
        (lambda p: p.set_ball("pk8", b"\x01", "精灵球"), {"data": "01"}, "pokemon/set_ball"),
        (lambda p: p.crypt_block(1, b"\x01"), {"data": "01"}, "block/crypt"),
        (lambda p: p.sv_species(name="斯魔茶"), {"species": None}, "sv/species"),
    ],
    ids=["parse", "set_ball", "crypt_block", "sv_species"],
)
def test_each_method_posts_to_its_own_path(
    monkeypatch: pytest.MonkeyPatch,
    call: Callable[[Pkhex], object],
    outcome: dict[str, Any],
    path: str,
) -> None:
    """4 个新方法各自请求 根地址 + /api/v1/ + 自己的接口路径，方法是 POST。"""
    network = install(monkeypatch, [outcome])

    try:
        call(Pkhex("http://x:1/api/v1/execute"))
    except RuntimeError:
        pass  # 这里只看请求发到哪，响应内容不全不影响

    assert len(network.requests) == 1
    assert network.requests[0].full_url == f"http://x:1/api/v1/{path}"
    assert network.requests[0].get_method() == "POST"


def request_body(network: FakeNetwork, index: int = 0) -> dict[str, Any]:
    data = network.requests[index].data
    assert isinstance(data, bytes)
    body: dict[str, Any] = json.loads(data)
    return body


def pokemon_payload(**overrides: Any) -> dict[str, Any]:
    """服务回的一只宝可梦，内容是真机盒子里的闪光力壮鸡（samples.json 的标准答案）。"""
    payload: dict[str, Any] = {
        "species": 256,
        "form": 0,
        "name": "力壮鸡",
        "shiny": True,
        "ec": 1430841741,
        "level": 65,
        "gender": 0,
        "nature": "坦率",
        "nature_id": 6,
        "ability_number": 1,
        "ability_name": "猛火",
        "item": 0,
        "item_name": "(无)",
        "ball": "究极球",
        "moves": [519, 411, 297, 490],
        "pp": [10, 5, 15, 20],
        "hp": 168,
        "max_hp": 168,
        "ivs": [24, 31, 11, 31, 31, 31],
        "evs": [0, 0, 0, 0, 0, 0],
        "ribbons": "",
        "affixed_ribbon": "",
        "scale": None,
        "checksum_valid": True,
    }
    payload.update(overrides)
    return payload


def test_parse_sends_format_and_hex_records(monkeypatch: pytest.MonkeyPatch) -> None:
    """parse 的请求体是 {"format": ..., "records": [十六进制字符串...]}，顺序和传入的一样。"""
    network = install(monkeypatch, [{"pokemon": [pokemon_payload(), pokemon_payload()]}])

    Pkhex(API_URL).parse("pk9", [b"\x01\xab", b"\xff\x00"])

    body = request_body(network)
    assert body["format"] == "pk9"
    assert [record.lower() for record in body["records"]] == ["01ab", "ff00"]


def test_parse_converts_response_to_pokemon_records(monkeypatch: pytest.MonkeyPatch) -> None:
    """parse 把响应里的每只转成 PokemonRecord，moves、pp、ivs、evs 是 tuple，scale 为 null 时是 None。"""
    install(monkeypatch, [{"pokemon": [pokemon_payload()]}])

    records = Pkhex(API_URL).parse("pk8", [b"\x01"])

    assert records == [
        PokemonRecord(
            species=256,
            name="力壮鸡",
            form=0,
            shiny=True,
            ec=1430841741,
            level=65,
            gender=0,
            nature="坦率",
            nature_id=6,
            ability_number=1,
            ability_name="猛火",
            item=0,
            item_name="(无)",
            ball="究极球",
            moves=(519, 411, 297, 490),
            pp=(10, 5, 15, 20),
            hp=168,
            max_hp=168,
            ivs=(24, 31, 11, 31, 31, 31),
            evs=(0, 0, 0, 0, 0, 0),
            ribbons="",
            affixed_ribbon="",
            scale=None,
            checksum_valid=True,
        )
    ]
    record = records[0]
    assert isinstance(record.moves, tuple)
    assert isinstance(record.pp, tuple)
    assert isinstance(record.ivs, tuple)
    assert isinstance(record.evs, tuple)
    assert record.scale is None


def test_parse_keeps_scale_and_ribbons_when_present(monkeypatch: pytest.MonkeyPatch) -> None:
    """响应里 scale 是数字、ribbons 和 affixed_ribbon 有内容：原样放进 PokemonRecord。"""
    install(
        monkeypatch,
        [{"pokemon": [pokemon_payload(scale=128, ribbons="A、B", affixed_ribbon="B")]}],
    )

    record = Pkhex(API_URL).parse("pk9", [b"\x01"])[0]

    assert record.scale == 128
    assert record.ribbons == "A、B"
    assert record.affixed_ribbon == "B"


def test_parse_returns_records_in_response_order(monkeypatch: pytest.MonkeyPatch) -> None:
    """响应有两只：返回两条，顺序和响应一样。"""
    install(
        monkeypatch,
        [{"pokemon": [pokemon_payload(species=1), pokemon_payload(species=2)]}],
    )

    records = Pkhex(API_URL).parse("pk8", [b"\x01", b"\x02"])

    assert [record.species for record in records] == [1, 2]


def test_parse_empty_records_returns_empty_list_without_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """records 是空的：返回 []，不发请求。"""
    network = install(monkeypatch, [])

    assert Pkhex(API_URL).parse("pk8", []) == []
    assert network.requests == []


def test_parse_count_mismatch_raises_runtime_error_with_endpoint_and_counts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """传 3 条、响应只有 1 条：报错里有接口名，发出的 3 在前、收回的 1 在后。"""
    install(monkeypatch, [{"pokemon": [pokemon_payload()]}])

    with pytest.raises(RuntimeError) as exc_info:
        Pkhex(API_URL).parse("pk8", [b"\x01", b"\x02", b"\x03"])

    message = str(exc_info.value)
    assert "pokemon/parse" in message
    assert "3" in message
    assert "1" in message
    assert message.index("3") < message.index("1")


def test_parse_missing_field_raises_runtime_error_with_field_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """响应里的宝可梦少了 affixed_ribbon：抛 RuntimeError，报错里有接口名和 affixed_ribbon。"""
    payload = pokemon_payload()
    del payload["affixed_ribbon"]
    install(monkeypatch, [{"pokemon": [payload]}])

    with pytest.raises(RuntimeError, match="affixed_ribbon") as exc_info:
        Pkhex(API_URL).parse("pk8", [b"\x01"])

    assert "pokemon/parse" in str(exc_info.value)


def test_parse_missing_pokemon_key_raises_runtime_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """响应里没有 pokemon 字段：抛 RuntimeError，去掉接口路径后报错里仍有 pokemon。"""
    install(monkeypatch, [{}])

    with pytest.raises(RuntimeError) as exc_info:
        Pkhex(API_URL).parse("pk8", [b"\x01"])

    message = str(exc_info.value)
    assert "pokemon/parse" in message
    assert "pokemon" in message.replace("pokemon/parse", "")


def test_set_ball_sends_format_hex_data_and_ball(monkeypatch: pytest.MonkeyPatch) -> None:
    """set_ball 的请求体是 {"format": ..., "data": 十六进制, "ball": 球名}。"""
    network = install(monkeypatch, [{"data": "01AB"}])

    Pkhex(API_URL).set_ball("pk9", b"\x01\xab", "大师球")

    body = request_body(network)
    assert body["format"] == "pk9"
    assert body["data"].lower() == "01ab"
    assert body["ball"] == "大师球"


def test_set_ball_returns_bytes_decoded_from_response(monkeypatch: pytest.MonkeyPatch) -> None:
    """响应 {"data": "0A0B"}：返回 bytes b"\\x0a\\x0b"。"""
    install(monkeypatch, [{"data": "0A0B"}])

    result = Pkhex(API_URL).set_ball("pk8", b"\x01\x02", "大师球")

    assert isinstance(result, bytes)
    assert result == b"\x0a\x0b"


def test_set_ball_missing_data_raises_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """响应里没有 data 字段：抛 RuntimeError，报错里有接口名和 data。"""
    install(monkeypatch, [{}])

    with pytest.raises(RuntimeError, match="data") as exc_info:
        Pkhex(API_URL).set_ball("pk8", b"\x01", "大师球")

    assert "pokemon/set_ball" in str(exc_info.value)


def test_crypt_block_sends_key_and_hex_data(monkeypatch: pytest.MonkeyPatch) -> None:
    """crypt_block 的请求体是 {"key": 整数, "data": 十六进制}。"""
    network = install(monkeypatch, [{"data": "FF00"}])

    Pkhex(API_URL).crypt_block(4000000000, b"\x01\x02")

    body = request_body(network)
    assert body["key"] == 4000000000
    assert body["data"].lower() == "0102"


def test_crypt_block_returns_bytes_decoded_from_response(monkeypatch: pytest.MonkeyPatch) -> None:
    """响应 {"data": "FF00"}：返回 bytes b"\\xff\\x00"。"""
    install(monkeypatch, [{"data": "FF00"}])

    result = Pkhex(API_URL).crypt_block(1, b"\x01\x02")

    assert isinstance(result, bytes)
    assert result == b"\xff\x00"


def test_crypt_block_empty_data_returns_empty_bytes_without_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """data 是空的：返回 b""，不发请求。"""
    network = install(monkeypatch, [])

    assert Pkhex(API_URL).crypt_block(1, b"") == b""
    assert network.requests == []


def test_sv_species_by_name_sends_only_name(monkeypatch: pytest.MonkeyPatch) -> None:
    """按名字查：请求体正好是 {"name": 名字}。"""
    network = install(monkeypatch, [{"species": None}])

    Pkhex(API_URL).sv_species(name="斯魔茶")

    assert request_body(network) == {"name": "斯魔茶"}


def test_sv_species_by_internal_sends_only_internal(monkeypatch: pytest.MonkeyPatch) -> None:
    """按内部编号查：请求体正好是 {"internal": 编号}，编号是 0 也要发。"""
    network = install(monkeypatch, [{"species": None}])

    Pkhex(API_URL).sv_species(internal=0)

    assert request_body(network) == {"internal": 0}


def test_sv_species_returns_sv_species(monkeypatch: pytest.MonkeyPatch) -> None:
    """响应有 species：返回 SvSpecies(name, national, internal)。"""
    install(monkeypatch, [{"species": {"name": "斯魔茶", "national": 1012, "internal": 1024}}])

    result = Pkhex(API_URL).sv_species(name="斯魔茶")

    assert result == SvSpecies(name="斯魔茶", national=1012, internal=1024)


def test_sv_species_null_response_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    """响应 {"species": null}：返回 None。"""
    install(monkeypatch, [{"species": None}])

    assert Pkhex(API_URL).sv_species(internal=99999) is None


@pytest.mark.parametrize(
    "kwargs",
    [{"name": "斯魔茶", "internal": 1024}, {}],
    ids=["both", "neither"],
)
def test_sv_species_needs_exactly_one_argument(
    monkeypatch: pytest.MonkeyPatch, kwargs: dict[str, Any]
) -> None:
    """name 和 internal 都给、都不给：抛 ValueError，不发请求。"""
    network = install(monkeypatch, [])

    with pytest.raises(ValueError):
        Pkhex(API_URL).sv_species(**kwargs)

    assert network.requests == []


def test_new_method_url_error_retries_with_same_delays_as_execute(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """新方法一直连不上：调 5 次 urlopen，sleep 是 1、2、4、8，抛 RuntimeError，报错里有地址和容器名。"""
    network = install(monkeypatch, [urllib.error.URLError("refused") for _ in range(5)])

    with pytest.raises(RuntimeError) as exc_info:
        Pkhex(API_URL).crypt_block(1, b"\x01")

    assert len(network.requests) == 5
    assert network.sleeps == [1, 2, 4, 8]
    assert API_URL in str(exc_info.value)
    assert "switch-pkhex-api" in str(exc_info.value)


def test_new_method_timeout_is_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    """第一次超时、第二次正常：返回结果，sleep 是 1。"""
    network = install(monkeypatch, [TimeoutError(), {"data": "01"}])

    assert Pkhex(API_URL).crypt_block(1, b"\x00") == b"\x01"
    assert network.sleeps == [1]


def test_new_method_http_400_does_not_retry_and_includes_path_and_detail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """服务回 400 {"error", "detail"}：只请求一次，不 sleep，抛 RuntimeError，报错里有接口路径和 detail。"""
    body = json.dumps({"error": "unknown_ball", "detail": "球名不对：xx"}).encode()
    error = urllib.error.HTTPError(
        f"{API_URL}/api/v1/pokemon/set_ball",
        400,
        "Bad Request",
        email.message.Message(),
        io.BytesIO(body),
    )
    network = install(monkeypatch, [error])

    with pytest.raises(RuntimeError) as exc_info:
        Pkhex(API_URL).set_ball("pk8", b"\x01", "xx")

    assert "pokemon/set_ball" in str(exc_info.value)
    assert "球名不对：xx" in str(exc_info.value)
    assert len(network.requests) == 1
    assert network.sleeps == []


def test_execute_http_error_without_detail_uses_raw_body(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """execute 编译失败，服务回 400 JSON 但没有 detail：不重试，报错里有响应原文（含 compilation_failed 和诊断内容 CS1002-diag）。"""
    body = json.dumps(
        {"error": "compilation_failed", "diagnostics": [{"message": "CS1002-diag", "line": 1}]}
    ).encode()
    error = urllib.error.HTTPError(
        EXECUTE_URL, 400, "Bad Request", email.message.Message(), io.BytesIO(body)
    )
    network = install(monkeypatch, [error])

    with pytest.raises(RuntimeError) as exc_info:
        Pkhex(API_URL).execute("bad code", {})

    assert "compilation_failed" in str(exc_info.value)
    assert "CS1002-diag" in str(exc_info.value)
    assert len(network.requests) == 1
    assert network.sleeps == []

"""调用本机的 PKHeX.Core API：4 个固定接口，另有 execute 执行一段 C# 脚本。"""

import json
import time
import urllib.error
import urllib.request
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

PokemonFormat = Literal["pk8", "pk9"]


@dataclass(frozen=True)
class PokemonRecord:
    """pokemon/parse 解析出的一只宝可梦。"""

    # 种类编号
    species: int
    # 名字；编号超出名字表范围时是 ""
    name: str
    # 形态
    form: int
    # 是否闪光
    shiny: bool
    # 加密常数
    ec: int
    # 等级
    level: int
    # 性别
    gender: int
    # 性格名
    nature: str
    # 性格编号
    nature_id: int
    # 特性栏位（1、2、4）
    ability_number: int
    # 特性名
    ability_name: str
    # 携带道具编号
    item: int
    # 携带道具名字
    item_name: str
    # 球名
    ball: str
    # 四个招式编号
    moves: tuple[int, int, int, int]
    # 四个招式的 PP
    pp: tuple[int, int, int, int]
    # 当前 HP
    hp: int
    # 最大 HP
    max_hp: int
    # 个体值，顺序 HP、攻击、防御、特攻、特防、速度
    ivs: tuple[int, int, int, int, int, int]
    # 努力值，顺序同 ivs
    evs: tuple[int, int, int, int, int, int]
    # 有的全部证章和奖章，按编号从小到大，用「、」隔开；没有是 ""
    ribbons: str
    # 戴着的那个奖章；没戴是 ""
    affixed_ribbon: str
    # PK9 的体型；PK8 是 None
    scale: int | None
    # 校验和是否正确
    checksum_valid: bool


@dataclass(frozen=True)
class SvSpecies:
    """朱紫的种类：名字、全国图鉴编号、内部编号。"""

    # 种类名
    name: str
    # 全国图鉴编号
    national: int
    # 朱紫的内部编号
    internal: int


class Pkhex:
    """PKHeX.Core API 的客户端。服务用 docker/pkhex-reader 启动。"""

    DEFAULT_API_URL = "http://127.0.0.1:8787"
    RETRY_DELAYS = (1, 2, 4, 8)
    _LEGACY_SUFFIX = "/api/v1/execute"

    def __init__(self, api_url: str | None = None):
        url = (api_url or self.DEFAULT_API_URL).rstrip("/")
        # 兼容旧的 .env：PKHEX_API_URL 以前写的是 execute 的完整地址
        url = url.removesuffix(self._LEGACY_SUFFIX).rstrip("/")
        self._api_url = url

    def execute(self, code: str, data: dict[str, Any]) -> Any:
        """执行一段 C# 脚本，data 在脚本里是 Input，返回脚本 return 的值。

        连不上会重试几次，还是不行或者脚本报错抛 RuntimeError。
        """
        payload = self._post("execute", {"code": code, "input": data})
        if "error" in payload:
            raise RuntimeError(f"PKHeX API 解析失败：{payload['error']}")
        return payload.get("result")

    def parse(self, format: PokemonFormat, records: Sequence[bytes]) -> list[PokemonRecord]:
        """解析一批加密的宝可梦，条数和顺序和 records 一样。"""
        if not records:
            return []
        path = "pokemon/parse"
        payload = self._post(path, {"format": format, "records": [r.hex() for r in records]})
        items = self._field(path, payload, "pokemon")
        if len(items) != len(records):
            raise RuntimeError(
                f"PKHeX API {path} 返回的条数不对：发了 {len(records)} 条，回了 {len(items)} 条"
            )
        return [self._to_record(path, item) for item in items]

    def set_ball(self, format: PokemonFormat, data: bytes, ball: str) -> bytes:
        """把一只加密的宝可梦的球改成 ball，返回改好、重新加密的数据。"""
        path = "pokemon/set_ball"
        payload = self._post(path, {"format": format, "data": data.hex(), "ball": ball})
        return bytes.fromhex(self._field(path, payload, "data"))

    def crypt_block(self, key: int, data: bytes) -> bytes:
        """data 和 key 产生的字节依次异或；加密和解密是同一个操作。"""
        if not data:
            return b""
        path = "block/crypt"
        payload = self._post(path, {"key": key, "data": data.hex()})
        return bytes.fromhex(self._field(path, payload, "data"))

    def sv_species(
        self, *, name: str | None = None, internal: int | None = None
    ) -> SvSpecies | None:
        """按名字或朱紫的内部编号查种类，name 和 internal 正好给一个；查不到返回 None。"""
        if (name is None) == (internal is None):
            raise ValueError("name 和 internal 必须正好给一个")
        path = "sv/species"
        query: dict[str, Any] = {"name": name} if name is not None else {"internal": internal}
        species = self._field(path, self._post(path, query), "species")
        if species is None:
            return None
        return SvSpecies(
            name=self._field(path, species, "name"),
            national=self._field(path, species, "national"),
            internal=self._field(path, species, "internal"),
        )

    def _to_record(self, path: str, item: dict[str, Any]) -> PokemonRecord:
        def get(key: str) -> Any:
            return self._field(path, item, key)

        return PokemonRecord(
            species=get("species"),
            name=get("name"),
            form=get("form"),
            shiny=get("shiny"),
            ec=get("ec"),
            level=get("level"),
            gender=get("gender"),
            nature=get("nature"),
            nature_id=get("nature_id"),
            ability_number=get("ability_number"),
            ability_name=get("ability_name"),
            item=get("item"),
            item_name=get("item_name"),
            ball=get("ball"),
            moves=(*get("moves"),),
            pp=(*get("pp"),),
            hp=get("hp"),
            max_hp=get("max_hp"),
            ivs=(*get("ivs"),),
            evs=(*get("evs"),),
            ribbons=get("ribbons"),
            affixed_ribbon=get("affixed_ribbon"),
            scale=get("scale"),
            checksum_valid=get("checksum_valid"),
        )

    @staticmethod
    def _field(path: str, container: dict[str, Any], key: str) -> Any:
        try:
            return container[key]
        except (KeyError, TypeError) as exc:
            raise RuntimeError(f"PKHeX API {path} 的响应里少了字段 {key}") from exc

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        """POST 到 /api/v1/<path>，返回响应 JSON。连不上会重试，服务回 HTTP 错误不重试。"""
        request = urllib.request.Request(
            f"{self._api_url}/api/v1/{path}",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            for attempt in range(len(self.RETRY_DELAYS) + 1):
                try:
                    with urllib.request.urlopen(request, timeout=15) as response:
                        payload: dict[str, Any] = json.load(response)
                    return payload
                except urllib.error.HTTPError as error:
                    # 服务有回应，是请求本身不对（比如脚本编译不过），重试没有用
                    raise RuntimeError(
                        f"PKHeX API {path} 请求失败：{self._error_detail(error)}"
                    ) from error
                except (
                    urllib.error.URLError,
                    TimeoutError,
                    ConnectionError,
                    json.JSONDecodeError,
                ):
                    if attempt == len(self.RETRY_DELAYS):
                        raise
                    time.sleep(self.RETRY_DELAYS[attempt])
        except (
            urllib.error.URLError,
            TimeoutError,
            ConnectionError,
            json.JSONDecodeError,
        ) as exc:
            raise RuntimeError(
                f"无法调用 PKHeX API（{self._api_url}），请确认 switch-pkhex-api 容器正在运行"
            ) from exc
        raise AssertionError("unreachable")  # pragma: no cover

    @staticmethod
    def _error_detail(error: urllib.error.HTTPError) -> str:
        text = error.read().decode(errors="replace")
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            return text
        if isinstance(parsed, dict) and "detail" in parsed:
            code = parsed.get("error")
            return f"{code}：{parsed['detail']}" if code else str(parsed["detail"])
        return text

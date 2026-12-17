"""Pkhex：本机 PKHeX 服务的客户端。"""

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from enum import IntEnum
from typing import Any


class Gender(IntEnum):
    """PKHeX 的性别编号。"""

    MALE = 0
    FEMALE = 1
    GENDERLESS = 2


@dataclass(frozen=True)
class ParsedPokemon:
    """PKHeX 解析出的一只宝可梦里用到的字段。species 是 0 是空的格子。"""

    species: int
    name: str
    shiny: bool
    gender: Gender
    scale: int | None
    # 有的全部证章和奖章，「、」隔开；没有是空字符串
    ribbons: str


class Pkhex:
    """PKHeX 服务的客户端：存档块的加解密、解析宝可梦。服务用 docker/pkhex-reader 启动，接口都在 /api/v1/ 下。

    连不上、服务回 HTTP 错误、响应里少了字段都抛 RuntimeError。
    """

    # 连不上时每次重试前等几秒，全用完还连不上就报错
    RETRY_DELAYS = (1, 2, 4, 8)
    # 一次请求最多等几秒，超过就当连不上，走重试
    REQUEST_TIMEOUT = 15

    def __init__(self, api_url: str):
        self._api_url = api_url.rstrip("/")

    def crypt_block(self, key: int, data: bytes) -> bytes:
        """朱紫的存档块用 key 加密或解密 data：加密和解密是同一个操作。"""
        if not data:
            return b""
        path = "block/crypt"
        payload = self._post(path, {"key": key, "data": data.hex()})
        return bytes.fromhex(self._field(path, payload, "data"))

    def parse_pokemon(self, records: list[bytes]) -> list[ParsedPokemon]:
        """解析一批加密的 PK9（队伍格式，0x158 字节），条数、顺序和 records 一样。"""
        if not records:
            return []
        path = "pokemon/parse"
        payload = self._post(path, {"format": "pk9", "records": [r.hex() for r in records]})
        return [
            ParsedPokemon(
                species=self._field(path, item, "species"),
                name=self._field(path, item, "name"),
                shiny=self._field(path, item, "shiny"),
                gender=Gender(self._field(path, item, "gender")),
                scale=self._field(path, item, "scale"),
                ribbons=self._field(path, item, "ribbons"),
            )
            for item in self._field(path, payload, "pokemon")
        ]

    @staticmethod
    def _field(path: str, container: dict[str, Any], key: str) -> Any:
        try:
            return container[key]
        except (KeyError, TypeError) as exc:
            raise RuntimeError(f"PKHeX API {path} 的响应里少了字段 {key}") from exc

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        """POST 到 /api/v1/<path>，返回响应 JSON。连不上、响应不是 JSON 会重试，服务回 HTTP 错误不重试。"""
        request = urllib.request.Request(
            f"{self._api_url}/api/v1/{path}",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        last_error: Exception | None = None
        for delay in (*self.RETRY_DELAYS, None):
            try:
                with urllib.request.urlopen(request, timeout=self.REQUEST_TIMEOUT) as response:
                    payload: dict[str, Any] = json.load(response)
                return payload
            except urllib.error.HTTPError as error:
                # 服务有回应，是请求本身不对，重试没有用
                raise RuntimeError(
                    f"PKHeX API {path} 请求失败：{self._error_detail(error)}"
                ) from error
            except (
                urllib.error.URLError,
                TimeoutError,
                ConnectionError,
                json.JSONDecodeError,
            ) as error:
                last_error = error
            if delay is not None:
                time.sleep(delay)
        # 服务回了内容但不是 JSON，和连不上分开报，免得让人去查容器
        reason = (
            f"PKHeX API {path} 的响应不是 JSON：{last_error}"
            if isinstance(last_error, json.JSONDecodeError)
            else f"无法调用 PKHeX API（{self._api_url}），请确认 switch-pkhex-api 容器正在运行"
        )
        raise RuntimeError(reason) from last_error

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

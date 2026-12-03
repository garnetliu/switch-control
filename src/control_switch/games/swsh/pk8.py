"""通过 PKHeX.Core API 解析游戏内的 PK8 记录。"""

import time
from collections.abc import Callable, Sequence

from control_switch.clients import Pkhex, PokemonRecord


class Pk8Reader:
    """从内存读 PK8 记录并解析。"""

    PK8_SIZE = 0x158
    READ_ATTEMPTS = 16
    READ_INTERVAL = 0.5

    def __init__(self, pkhex: Pkhex, peek: Callable[[int, int], bytes]):
        self._pkhex = pkhex
        self._peek = peek

    def read(self, addresses: Sequence[int]) -> list[PokemonRecord]:
        """按地址读取一批 PK8；校验和不对就隔一会儿重读。"""
        for attempt in range(self.READ_ATTEMPTS):
            records = self.parse([self._peek(address, self.PK8_SIZE) for address in addresses])
            if all(record.checksum_valid for record in records):
                return records
            if attempt < self.READ_ATTEMPTS - 1:
                time.sleep(self.READ_INTERVAL)
        raise RuntimeError("PK8 内存记录校验失败")

    def parse(self, records: Sequence[bytes]) -> list[PokemonRecord]:
        """用 PKHeX 解析一批 PK8 原始记录。"""
        return self._pkhex.parse("pk8", records)

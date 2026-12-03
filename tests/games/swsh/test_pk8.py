"""control_switch.games.swsh.pk8：Pk8Reader。

pkhex 和 peek 都用假的：pkhex 的 parse 按调用顺序返回事先给定的 PokemonRecord 并记下每次的
format 和 records，peek 记下地址，time.sleep 换成不等待。不连 PKHeX 服务。
"""

from collections.abc import Callable, Sequence
from typing import Any, cast

import pytest

from control_switch.clients import PokemonFormat, PokemonRecord
from control_switch.games.swsh.pk8 import Pk8Reader

MakeRecord = Callable[..., PokemonRecord]


class FakePkhex:
    """parse 按调用顺序返回给定的结果；记下每次传来的 format 和 records。"""

    def __init__(self, results: list[list[PokemonRecord]]) -> None:
        self.results = results
        self.calls: list[tuple[PokemonFormat, Sequence[bytes]]] = []

    def parse(self, format: PokemonFormat, records: Sequence[bytes]) -> list[PokemonRecord]:
        """记下调用，返回下一个结果。"""
        self.calls.append((format, records))
        return self.results[len(self.calls) - 1]


class FakePeek:
    """记下读过的 (地址, 大小)，每次返回由地址决定的字节。"""

    def __init__(self) -> None:
        self.calls: list[tuple[int, int]] = []

    def __call__(self, address: int, size: int) -> bytes:
        self.calls.append((address, size))
        return bytes([address & 0xFF]) * 2


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """time.sleep 换成只记录不等待，返回记录的列表。"""
    sleeps: list[float] = []
    monkeypatch.setattr("control_switch.games.swsh.pk8.time.sleep", sleeps.append)
    return sleeps


def make_reader(results: list[list[PokemonRecord]]) -> tuple[Pk8Reader, FakePkhex, FakePeek]:
    pkhex = FakePkhex(results)
    peek = FakePeek()
    return Pk8Reader(cast(Any, pkhex), peek), pkhex, peek


def test_read_returns_records_when_checksum_valid_first_time(
    make_record: MakeRecord, no_sleep: list[float]
) -> None:
    """read：第一次校验和就对，直接返回，每个地址各读 0x158 字节，parse 调 1 次且 format 是 pk8，不等待。"""
    good = [make_record(species=1), make_record(species=2)]
    reader, pkhex, peek = make_reader([good])
    assert reader.read([0x10, 0x20]) == good
    assert peek.calls == [(0x10, 0x158), (0x20, 0x158)]
    assert len(pkhex.calls) == 1
    assert pkhex.calls[0][0] == "pk8"
    assert pkhex.calls[0][1] == [bytes([0x10]) * 2, bytes([0x20]) * 2]
    assert no_sleep == []


def test_read_rereads_when_checksum_invalid_then_returns_second(
    make_record: MakeRecord, no_sleep: list[float]
) -> None:
    """read：第一次有一条 checksum_valid 为 False，第二次都为 True，返回第二次的结果，parse 调 2 次，中间等了 0.5 秒。"""
    bad = [make_record(species=1), make_record(species=2, checksum_valid=False)]
    good = [make_record(species=1), make_record(species=2)]
    reader, pkhex, peek = make_reader([bad, good])
    assert reader.read([0x10, 0x20]) == good
    assert peek.calls == [(0x10, 0x158), (0x20, 0x158)] * 2
    assert len(pkhex.calls) == 2
    assert no_sleep == [0.5]


def test_read_raises_after_all_attempts_fail(
    make_record: MakeRecord, no_sleep: list[float]
) -> None:
    """read：一直不对，parse 调 16 次后抛 RuntimeError("PK8 内存记录校验失败")，最后一轮后不再等待。"""
    bad = [make_record(checksum_valid=False)]
    reader, pkhex, peek = make_reader([bad] * 20)
    with pytest.raises(RuntimeError) as error:
        reader.read([0x10])
    assert str(error.value) == "PK8 内存记录校验失败"
    assert Pk8Reader.READ_ATTEMPTS == 16
    assert len(pkhex.calls) == 16
    assert len(peek.calls) == 16
    assert len(no_sleep) == 15


def test_parse_passes_records_to_pkhex_parse_as_pk8(make_record: MakeRecord) -> None:
    """parse(records)：原样转给 Pkhex.parse("pk8", records)，返回它的结果。"""
    parsed = [make_record(species=1), make_record(species=2)]
    reader, pkhex, _ = make_reader([parsed])
    records = [b"\x01\xab", b"\xff\x00"]
    assert reader.parse(records) == parsed
    assert pkhex.calls == [("pk8", records)]

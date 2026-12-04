"""scripts/set_lair_items.py：把道具数量写进内存的那段位运算。

脚本不在包里，用文件路径加载。只测纯逻辑 _set_count，不连 Switch。
"""

import importlib.util
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "set_lair_items.py"

SHIFT = 15  # 数量在第 15 位起


def _slot(item: int, count: int) -> int:
    """按道具块的编码拼一格：低 11 位编号，第 15 位起 10 位数量。"""
    return (item & 0x7FF) | ((count & 0x3FF) << SHIFT)


def _pouch(*slots: int) -> bytes:
    """把若干格拼成一个口袋的字节（每格 4 字节小端）。"""
    return b"".join(value.to_bytes(4, "little") for value in slots)


@pytest.fixture
def script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("set_lair_items_under_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_updates_count_of_an_item_already_in_the_pouch(
    script: ModuleType, make_memory: Callable[..., Any]
) -> None:
    """口袋里已经有这个道具：只把数量改成 999，写回它那一格，返回原来的数量。"""
    pouch = _pouch(_slot(0, 0), _slot(851, 5), _slot(4, 20))
    memory = make_memory(data={0x1000: pouch})
    old = script._set_count(memory, 0x1000, 3, 851, 999)
    assert old == 5
    assert memory.writes == [(0x1000 + 4, _slot(851, 999).to_bytes(4, "little"))]


def test_keeps_other_bits_when_updating_count(
    script: ModuleType, make_memory: Callable[..., Any]
) -> None:
    """改数量时留着这一格的其它位（编号和别的标志位），只换数量那几位。"""
    original = _slot(851, 5) | (1 << 30)  # 第 30 位当作「是否新获得」之类的标志
    memory = make_memory(data={0x1000: _pouch(original)})
    script._set_count(memory, 0x1000, 1, 851, 999)
    (_, written) = memory.writes[0]
    assert int.from_bytes(written, "little") == _slot(851, 999) | (1 << 30)


def test_writes_into_first_empty_slot_when_item_absent(
    script: ModuleType, make_memory: Callable[..., Any]
) -> None:
    """口袋里没有这个道具：写进第一个空格（编号 0），返回 0。"""
    pouch = _pouch(_slot(4, 20), _slot(0, 0), _slot(0, 0))
    memory = make_memory(data={0x1000: pouch})
    old = script._set_count(memory, 0x1000, 3, 1604, 999)
    assert old == 0
    assert memory.writes == [(0x1000 + 4, _slot(1604, 999).to_bytes(4, "little"))]


def test_does_not_write_when_count_already_at_target(
    script: ModuleType, make_memory: Callable[..., Any]
) -> None:
    """数量已经是 999 了：不写内存。"""
    memory = make_memory(data={0x1000: _pouch(_slot(851, 999))})
    assert script._set_count(memory, 0x1000, 1, 851, 999) == 999
    assert memory.writes == []


def test_raises_when_pouch_is_full(
    script: ModuleType, make_memory: Callable[..., Any]
) -> None:
    """口袋满了、又没有这个道具：抛 RuntimeError。"""
    memory = make_memory(data={0x1000: _pouch(_slot(4, 1), _slot(5, 1))})
    with pytest.raises(RuntimeError, match="口袋满了"):
        script._set_count(memory, 0x1000, 2, 1604, 999)
    assert memory.writes == []

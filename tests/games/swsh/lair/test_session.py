"""control_switch.games.swsh.lair.session：LairSession 的创建，Pkhex、pk8，创建时不读内存。

用假设备创建 LairSession（tests/games/swsh/lair/conftest.py 的 make_lair_session），
GameConfig.game_state_file 等路径指到临时目录。读内存的做法在 test_memory.py。
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from control_switch.device import Devices
from control_switch.games.swsh.lair.session import LairSession
from control_switch.games.swsh.pk8 import Pk8Reader
from control_switch.settings import build_settings

SessionFactory = Callable[..., LairSession]


# ---------------------------------------------------------------- Pkhex、pk8


def test_pkhex_is_created_with_api_url_from_settings(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pkhex 换成记下参数的假类：用 PKHEX_API_URL=http://x 的 Settings 建 LairSession，假类收到的 api_url 是 http://x。"""
    received: list[str | None] = []

    class RecordingPkhex:
        def __init__(self, api_url: str | None = None) -> None:
            received.append(api_url)

    monkeypatch.setattr("control_switch.games.swsh.lair.session.Pkhex", RecordingPkhex)
    make_lair_session(settings=build_settings({}, pkhex_api_url="http://x"))
    assert received == ["http://x"]


def test_session_has_pk8_and_no_pkhex_attribute(make_lair_session: SessionFactory) -> None:
    """LairSession 有 pk8（Pk8Reader），没有 pkhex（旧名字）。"""
    sw = make_lair_session()
    assert isinstance(sw.pk8, Pk8Reader)
    assert not hasattr(sw, "pkhex")


# ---------------------------------------------------------------- 创建时不读内存


def test_creating_session_does_not_read_memory(make_lair_session: SessionFactory) -> None:
    """创建 LairSession：假内存的 title_id、peek、peek_absolute 一次都没调（Title ID 要到 memory.other_version(sw) 才读）。"""
    sw = make_lair_session()
    memory: Any = sw.memory
    assert memory.reads == []
    assert memory.title_calls == 0


def test_session_can_be_created_without_memory_and_reading_pk8_then_raises(
    lair_root: Path, make_screen: Callable[..., Any], controller: Any
) -> None:
    """机器的 memory 是 none：LairSession 能创建；真的去读 PK8 时才抛 RuntimeError，报错里有「memory 不能是 none」。"""
    devices = Devices(make_screen([b"img"]), controller, None)
    sw = LairSession(build_settings({"memory": "none"}), devices)
    assert sw.has_memory is False
    with pytest.raises(RuntimeError, match="memory 不能是 none"):
        sw.pk8.read([0x1000])

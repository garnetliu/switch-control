"""readers.record_hps_after_battle、readers.record_swap_screen：读的函数两种机器都调，函数里按机器配置决定读不读，只记进 game。"""

import importlib
import logging
from collections.abc import Callable
from types import ModuleType
from typing import Any

import pytest

from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.session import LairSession

readers: ModuleType = importlib.import_module("control_switch.games.swsh.lair.readers")

RECTS = GameConfig.rects
SessionFactory = Callable[..., LairSession]
TEAM = [("pangoro", 1.0), ("maractus", 1.0), ("galvantula", 1.0), ("cofagrigus", 1.0)]


def swap_image(fake_images: Any, hps: list[str]) -> Any:
    """换不换的界面的假截图：队伍血量文字（自上而下），名字读不到。返回 FakeImage。"""
    lines = [
        (text, ((0.2, 0.35 + 0.1 * index), (0.3, 0.4 + 0.1 * index)))
        for index, text in enumerate(hps)
    ]
    token = fake_images.add(texts={RECTS.swap_options[0]: "替换"}, lines={RECTS.swap_hp: lines})
    return fake_images.image(token)


def test_record_hps_after_battle_without_memory_does_nothing(
    make_lair_session_without_memory: SessionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """没破解：不读、不抛错、不记警告，game.team 不变。"""
    sw = make_lair_session_without_memory()
    sw.game.team = list(TEAM)
    readers.record_hps_after_battle(sw)
    assert sw.game.team == TEAM
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_record_hps_after_battle_with_memory_records_what_memory_reads(
    make_lair_session: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """能读内存：把读到的打完的血量写进 game.team。"""
    after = [("pangoro", 0.3), ("maractus", 1.0), ("galvantula", 0.5), ("cofagrigus", 1.0)]
    monkeypatch.setattr(readers, "read_hps_after_battle", lambda sw: list(after))
    sw = make_lair_session()
    sw.game.team = list(TEAM)
    readers.record_hps_after_battle(sw)
    assert sw.game.team == after


def test_record_hps_after_battle_with_memory_warns_and_keeps_team_when_unreadable(
    make_lair_session: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """能读内存、读不出来（RuntimeError）：记「打完的血量没读出来」的警告，game.team 不变。"""

    def fail(sw: LairSession) -> list[tuple[str, float]]:
        raise RuntimeError("战斗数据里的种类是 0")

    monkeypatch.setattr(readers, "read_hps_after_battle", fail)
    sw = make_lair_session()
    sw.game.team = list(TEAM)
    readers.record_hps_after_battle(sw)
    assert sw.game.team == TEAM
    assert any("打完的血量没读出来" in r.getMessage() for r in caplog.records)


def test_record_swap_screen_without_memory_records_four_hps(
    make_lair_session_without_memory: SessionFactory, fake_images: Any
) -> None:
    """没破解：换不换界面上四行血量（自上而下）写进 game.team，名字不变；刚抓到的读不出返回 None。"""
    sw = make_lair_session_without_memory()
    sw.game.team = list(TEAM)
    caught = readers.record_swap_screen(
        sw, swap_image(fake_images, ["100/100", "80/100", "60/100", "40/100"])
    )
    assert caught is None
    assert sw.game.team == [
        ("pangoro", 1.0),
        ("maractus", 0.8),
        ("galvantula", 0.6),
        ("cofagrigus", 0.4),
    ]


def test_record_swap_screen_without_memory_warns_and_keeps_team_when_hps_incomplete(
    make_lair_session_without_memory: SessionFactory,
    fake_images: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """没破解：血量只读到 3 行：记警告，game.team 不变。"""
    sw = make_lair_session_without_memory()
    sw.game.team = [(name, 0.5) for name, _ in TEAM]
    readers.record_swap_screen(sw, swap_image(fake_images, ["100/100", "80/100", "60/100"]))
    assert sw.game.team == [(name, 0.5) for name, _ in TEAM]
    assert any(r.levelno >= logging.WARNING for r in caplog.records)


def test_record_swap_screen_with_memory_reads_nothing(
    make_lair_session: SessionFactory, fake_images: Any
) -> None:
    """能读内存：不读画面，返回 None，game.team 不变（血量已经在「捕捉 / 不捕捉」界面读过）。"""
    sw = make_lair_session()
    sw.game.team = list(TEAM)
    image = swap_image(fake_images, ["100/100", "80/100", "60/100", "40/100"])
    assert readers.record_swap_screen(sw, image) is None
    assert sw.game.team == TEAM

"""steps.catch 在没破解的机器上（has_memory 是 False，没有 seed）：按画面上读到的数据决定换不换。

画面用假截图（conftest 的 fake_images）。换不换的界面上读不出刚抓到的是谁（假截图上没有名字），
此时照上游：自己血最少就换。队伍 pangoro、maractus、galvantula、cofagrigus 是第一场战斗读到的。
"""

import importlib
import logging
from collections.abc import Callable, Sequence
from types import ModuleType
from typing import Any

import pytest

from control_switch.games.swsh.lair import upstream
from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.map import Maps
from control_switch.games.swsh.lair.session import LairSession

catch_module: ModuleType = importlib.import_module("control_switch.games.swsh.lair.steps.catch")
catch = catch_module.catch

RECTS = GameConfig.rects
SessionFactory = Callable[..., LairSession]
ImageFactory = Any

TEAM = ["pangoro", "maractus", "galvantula", "cofagrigus"]


def catch_option(images: ImageFactory) -> bytes:
    return images.add(texts={RECTS.catch_option: "捕捉"})


def plain(images: ImageFactory) -> bytes:
    return images.add()


def ball_menu(images: ImageFactory) -> bytes:
    return images.add(
        texts={RECTS.ball_use: "使用", RECTS.ball_name: "究极球", RECTS.ball_count: "×26"}
    )


def swap_menu(images: ImageFactory, hps: list[str]) -> bytes:
    """换不换的界面：第一个选项是「替换」，hps 是队伍血量文字（自上而下），读不到刚抓到的名字。"""
    lines = [
        (text, ((0.2, 0.35 + 0.1 * index), (0.3, 0.4 + 0.1 * index)))
        for index, text in enumerate(hps)
    ]
    return images.add(texts={RECTS.swap_options[0]: "替换"}, lines={RECTS.swap_hp: lines})


def black(images: ImageFactory) -> bytes:
    return images.add(black=True)


def screens(images: ImageFactory, hps: list[str]) -> list[bytes]:
    """从「捕捉 / 不捕捉」到换不换之后黑屏的画面。"""
    return [
        catch_option(images),
        plain(images),
        ball_menu(images),
        plain(images),
        swap_menu(images, hps),
        black(images),
    ]


def first_stage(sw: LairSession) -> None:
    """第一关打完要抓宝可梦：没破解时 game.maps 里节点只有属性，没有遭遇的宝可梦；队伍是第一场战斗读到的。"""
    nodes = {
        str(row): [{"col": col, "type": "normal", "encounter": ""} for col in range(2)]
        for row in (1, 2, 3)
    }
    sw.game.maps = Maps(
        type="2x2",
        layout=0,
        rows=nodes,  # type: ignore[typeddict-item]
        route=[[0, 0], [1, 0], [2, 0], [3, 0], [4, 0]],
        current_index=1,
    )
    sw.game.num_caught = 0
    sw.game.team = [(name, 1.0) for name in TEAM]
    sw.game.planned = []


def warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]


def test_catch_without_memory_swaps_when_own_has_lowest_hp_and_caught_is_unreadable(
    make_lair_session_without_memory: SessionFactory,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """没破解、读不出刚抓到的是谁、自己血最少（20/100，队友 80、60、40）：换，最后按的是 A。"""
    sw = make_lair_session_without_memory(
        screens(fake_images, ["20/100", "80/100", "60/100", "40/100"])
    )
    first_stage(sw)
    assert catch(sw) == "path"
    assert controller.pressed == ["A", "A", "A"]


def test_catch_without_memory_keeps_own_when_a_teammate_has_lowest_hp_and_caught_is_unreadable(
    make_lair_session_without_memory: SessionFactory,
    fake_images: ImageFactory,
    controller: Any,
) -> None:
    """没破解、读不出刚抓到的是谁、自己满血而队友里有血更少的（100、80、60、40）：不换，最后按的是 B。"""
    sw = make_lair_session_without_memory(
        screens(fake_images, ["100/100", "80/100", "60/100", "40/100"])
    )
    first_stage(sw)
    assert catch(sw) == "path"
    assert controller.pressed == ["A", "A", "B"]


def test_catch_without_memory_does_not_try_to_read_hps_on_catch_screen(
    make_lair_session_without_memory: SessionFactory,
    fake_images: ImageFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """没破解：「捕捉 / 不捕捉」界面上读打完的血量什么都不做，不抛错也不记「打完的血量没读出来」的警告
    （血量改在换不换的界面上从画面读）。
    """
    caplog.set_level(logging.DEBUG)
    sw = make_lair_session_without_memory(
        screens(fake_images, ["100/100", "80/100", "60/100", "40/100"])
    )
    first_stage(sw)
    catch(sw)
    assert not any("打完的血量没读出来" in message for message in warnings(caplog))


def test_catch_without_memory_records_hps_read_from_swap_screen(
    make_lair_session_without_memory: SessionFactory,
    fake_images: ImageFactory,
) -> None:
    """没破解：换不换的界面上四行血量（自上而下）读进 game.team，名字不变。"""
    sw = make_lair_session_without_memory(
        screens(fake_images, ["100/100", "80/100", "60/100", "40/100"])
    )
    first_stage(sw)
    catch(sw)
    assert sw.game.team == [
        ("pangoro", 1.0),
        ("maractus", 0.8),
        ("galvantula", 0.6),
        ("cofagrigus", 0.4),
    ]


def test_catch_without_memory_decides_by_screen_not_by_seed(
    make_lair_session_without_memory: SessionFactory,
    fake_images: ImageFactory,
    controller: Any,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """has_memory 是 False：换不换走按画面的 upstream.decide_catch_now（收到的队伍是 game.team 的名字、
    换不换的界面上读到的血量、剩 4 条命），不走要 Walker 的 upstream.decide_catch；日志里写「按画面算」。
    """
    caplog.set_level(logging.DEBUG)
    calls: list[tuple[list[str], list[float], int]] = []

    def forbid(*args: object, **kwargs: object) -> object:
        raise AssertionError("没有 seed，不该走要 Walker 的算法")

    def decide_now(
        scorer: upstream.Scorer,
        team: Sequence[str],
        hps: Sequence[float],
        lives: int,
        caught: str | None,
    ) -> tuple[bool, dict[str, float]]:
        calls.append((list(team), list(hps), lives))
        return True, {"换": 2.0, "不换": 1.0}

    monkeypatch.setattr(upstream, "decide_catch", forbid)
    monkeypatch.setattr(upstream, "decide_catch_now", decide_now, raising=False)
    sw = make_lair_session_without_memory(
        screens(fake_images, ["100/100", "80/100", "60/100", "40/100"])
    )
    first_stage(sw)
    catch(sw)
    assert calls == [(TEAM, [1.0, 0.8, 0.6, 0.4], 4)]
    assert controller.pressed == ["A", "A", "A"]
    assert any("按画面算" in r.getMessage() for r in caplog.records)

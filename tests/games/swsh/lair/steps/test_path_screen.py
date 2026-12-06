"""steps.path 的研究员在没破解的机器上（has_memory 是 False，没有 seed）：按画面算。

照上游：在这一局还没见过的租借宝可梦里取对首领打分排中间的那只当作研究员会给的，比换和不换。
首领是 tapu-lele（lair_root 设的）。租借的 226 只里 Scorer.starter_score 最低的是 pyukumuku（1.98），
最高的是 copperajah（5.52），排中间的是 3.0 上下（用现有的 Scorer 跑出来的），
所以自己是 pyukumuku 时换、是 copperajah 时不换，不受排中间取哪一只的细节影响。
"""

import importlib
import logging
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from control_switch.games.swsh.lair import upstream
from control_switch.games.swsh.lair.session import LairSession
from control_switch.games.swsh.lair.team_status import UNKNOWN_POKEMON

module: ModuleType = importlib.import_module("control_switch.games.swsh.lair.steps.path")

IMAGES = Path(__file__).resolve().parents[4] / "images"
RESEARCHER_ASK = (IMAGES / "研究员问换不换.jpg").read_bytes()
RESEARCHER_GONE = (IMAGES / "研究员问话消失.jpg").read_bytes()

SessionFactory = Callable[..., LairSession]


def scientist_session(make: SessionFactory, own: str) -> LairSession:
    """没破解的机器，研究员问换不换，自己带的是 own，队友 maractus、galvantula、cofagrigus，全满血。"""
    sw = make([RESEARCHER_ASK, RESEARCHER_GONE])
    sw.game.team = [(name, 1.0) for name in (own, "maractus", "galvantula", "cofagrigus")]
    return sw


def test_handle_scientist_without_memory_swaps_when_own_is_weaker_than_middle_rental(
    make_lair_session_without_memory: SessionFactory, controller: Any
) -> None:
    """没破解：自己是打分最低的 pyukumuku，比当作研究员给的（排中间的租借）弱：按 A 换。"""
    sw = scientist_session(make_lair_session_without_memory, "pyukumuku")
    module._handle_scientist(sw)
    assert controller.pressed == ["A"]


def test_handle_scientist_without_memory_declines_when_own_is_stronger_than_middle_rental(
    make_lair_session_without_memory: SessionFactory, controller: Any
) -> None:
    """没破解：自己是打分最高的 copperajah，比当作研究员给的强：按 B 不换，自己还是 copperajah。"""
    sw = scientist_session(make_lair_session_without_memory, "copperajah")
    module._handle_scientist(sw)
    assert controller.pressed == ["B"]
    assert sw.game.team[0] == ("copperajah", 1.0)


def test_handle_scientist_without_memory_does_not_know_own_pokemon_after_swapping(
    make_lair_session_without_memory: SessionFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """没破解：换了之后画面上不显示给的是哪只，game.team[0] 记成 (UNKNOWN_POKEMON「不知道」, 满血)（等下一场战斗读），
    队友不动，日志写明「不知道」，也写「按画面算」。
    """
    caplog.set_level(logging.DEBUG)
    sw = scientist_session(make_lair_session_without_memory, "pyukumuku")
    module._handle_scientist(sw)
    assert sw.game.team[0] == (UNKNOWN_POKEMON, 1.0)
    assert [name for name, _ in sw.game.team[1:]] == ["maractus", "galvantula", "cofagrigus"]
    messages = [record.getMessage() for record in caplog.records]
    assert any("不知道" in message for message in messages)
    assert any("按画面算" in message for message in messages)


def test_handle_scientist_without_memory_does_not_use_seed_algorithm(
    make_lair_session_without_memory: SessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """has_memory 是 False：研究员走按画面的算法，不调要 Walker 的 upstream.decide_scientist。"""

    def forbid(*args: object, **kwargs: object) -> object:
        raise AssertionError("没有 seed，不该走要 Walker 的算法")

    monkeypatch.setattr(upstream, "decide_scientist", forbid)
    sw = scientist_session(make_lair_session_without_memory, "pyukumuku")
    module._handle_scientist(sw)

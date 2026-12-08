"""control_switch.actions.check_buttons：确认按键真的送到了画面上的这台 Switch。

home_shown 换成看「按过几次 HOME」返回事先给定的值，取图的假 Screen 也按同样的次数换图：
HOME 菜单时给 RESEARCHER，不是时给 ROUTE（两张图在 HOME 提示那块画面上差得够大，press_until_changed 认得出变化）。
不能按 control_switch.actions.check_buttons 这个路径换：actions/__init__.py 里的同名函数 check_buttons
把它盖住了，所以用 importlib 取模块。
时间是假的：time.monotonic 每调一次往前走 0.25 秒，超时的用例不用真等；
press_interval 设成 100 秒，等画面变化的 1 秒里不会补按 HOME。
"""

import importlib
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from control_switch.actions import check_buttons
from control_switch.device import DeviceCheckError
from control_switch.verify import ImageChecker

IMAGES = Path(__file__).resolve().parents[1] / "images"
ROUTE = (IMAGES / "路线上的界面-要走哪条路.jpg").read_bytes()
RESEARCHER = (IMAGES / "研究员问换不换.jpg").read_bytes()

SessionFactory = Callable[..., Any]


class HomeStateScreen:
    """假 Screen：按过 n 次 HOME 时，states[n] 为真返回 RESEARCHER（当作 HOME 菜单），否则返回 ROUTE。"""

    def __init__(self, controller: Any, states: Sequence[bool]) -> None:
        self.controller = controller
        self.states = list(states)

    def pixel_peek(self) -> bytes:
        """按 HOME 按过的次数选图，次数超出了就用最后一个状态。"""
        shown = self.states[min(self.controller.pressed.count("HOME"), len(self.states) - 1)]
        return RESEARCHER if shown else ROUTE

    def close(self) -> None:
        """什么都不做。"""


def install_states(
    sw: Any, monkeypatch: pytest.MonkeyPatch, controller: Any, states: Sequence[bool]
) -> None:
    """取图和 home_shown 都按 states[按过几次 HOME] 变，按的次数超出了就一直用最后一个。"""
    sw.screen = HomeStateScreen(controller, states)

    def home_shown(image: ImageChecker) -> bool:
        return states[min(controller.pressed.count("HOME"), len(states) - 1)]

    monkeypatch.setattr(
        importlib.import_module("control_switch.actions.check_buttons"), "home_shown", home_shown
    )


@pytest.fixture
def sw(make_session: SessionFactory, monkeypatch: pytest.MonkeyPatch) -> Any:
    """用假设备建的 Session，press_interval 设成 100，time.monotonic 换成每调一次走 0.25 秒的假时钟。"""
    session = make_session([ROUTE])
    session.config.press_interval = 100.0
    now = [1000.0]

    def monotonic() -> float:
        now[0] += 0.25
        return now[0]

    monkeypatch.setattr(time, "monotonic", monotonic)
    return session


def test_check_passes_and_presses_home_twice_when_in_game_at_first(
    sw: Any, controller: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """原来在游戏里（HOME 出现，再回去）：按了两次 HOME，不抛。"""
    install_states(sw, monkeypatch, controller, [False, True, False])
    check_buttons(sw)
    assert controller.pressed == ["HOME", "HOME"]


def test_check_passes_and_presses_home_once_when_on_home_at_first(
    sw: Any, controller: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """原来在 HOME 菜单（HOME 消失，回到游戏）：只按了一次 HOME，不抛。"""
    install_states(sw, monkeypatch, controller, [True, False])
    check_buttons(sw)
    assert controller.pressed == ["HOME"]


def test_check_raises_after_one_press_when_screen_never_changes_after_first_press(
    sw: Any, controller: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """在游戏里，第一次按完画面一直不变：抛 DeviceCheckError，只按了一次 HOME。"""
    install_states(sw, monkeypatch, controller, [False])
    with pytest.raises(DeviceCheckError, match="按键"):
        check_buttons(sw)
    assert controller.pressed == ["HOME"]


def test_check_raises_when_screen_never_changes_after_second_press(
    sw: Any, controller: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """在游戏里，第二次按完画面一直不变（停在 HOME 菜单）：抛 DeviceCheckError，按了两次 HOME。"""
    install_states(sw, monkeypatch, controller, [False, True])
    with pytest.raises(DeviceCheckError, match="按键"):
        check_buttons(sw)
    assert controller.pressed == ["HOME", "HOME"]


def test_check_raises_when_press_on_home_does_not_change_screen(
    sw: Any, controller: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """原来在 HOME 菜单，按了 HOME 画面一直不变：抛 DeviceCheckError，只按了一次 HOME。"""
    install_states(sw, monkeypatch, controller, [True])
    with pytest.raises(DeviceCheckError, match="按键"):
        check_buttons(sw)
    assert controller.pressed == ["HOME"]

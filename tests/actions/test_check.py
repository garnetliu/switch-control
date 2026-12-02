"""control_switch.actions.check：确认按键真的送到了画面上的这台 Switch。

control_switch.actions.check.home_shown 换成看「按过几次 HOME」返回事先给定的值：画面要保持 1 秒才算切换完，
等的时候会反复调用，次数定不了。不能按 control_switch.actions.restart 这个路径换，
actions/__init__.py 里的同名函数 restart 把它盖住了。
时间是假的：time.monotonic 每调一次往前走 0.25 秒，不用真等画面保持的那 1 秒。
config.check.timeout 设成 3.0（要比画面保持的 1 秒长），超时的用例不用等 10 秒。
"""

import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from control_switch.actions.check import check_controller_reaches_screen
from control_switch.device import DeviceCheckError

ROUTE = (
    Path(__file__).resolve().parents[1] / "images" / "路线上的界面-要走哪条路.jpg"
).read_bytes()

SessionFactory = Callable[..., Any]


def install_home_shown(
    monkeypatch: pytest.MonkeyPatch, controller: Any, states: Sequence[bool]
) -> None:
    """home_shown 换成返回 states[按过几次 HOME] 的函数，按的次数超出了就一直返回最后一个。"""

    def home_shown(sw: Any, screen: Any) -> bool:
        return states[min(controller.pressed.count("HOME"), len(states) - 1)]

    monkeypatch.setattr("control_switch.actions.check.home_shown", home_shown)


@pytest.fixture
def sw(make_session: SessionFactory, monkeypatch: pytest.MonkeyPatch) -> Any:
    """用假设备建的 Session，config.check.timeout 设成 3.0，time.monotonic 换成每调一次走 0.25 秒的假时钟。"""
    session = make_session([ROUTE])
    monkeypatch.setattr(session.config.check, "timeout", 3.0)
    now = [1000.0]

    def monotonic() -> float:
        now[0] += 0.25
        return now[0]

    monkeypatch.setattr(time, "monotonic", monotonic)
    return session


def test_check_passes_and_presses_home_twice_when_not_on_home_at_first(
    sw: Any, controller: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """原来不在 HOME（HOME 出现，再回去）：按了两次 HOME，不抛。"""
    install_home_shown(monkeypatch, controller, [False, True, False])
    check_controller_reaches_screen(sw)
    assert controller.pressed == ["HOME", "HOME"]


def test_check_passes_and_presses_home_three_times_when_on_home_at_first(
    sw: Any, controller: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """原来在 HOME（HOME 消失，再回来）：再按第三次回到游戏，一共按了三次 HOME，不抛。"""
    install_home_shown(monkeypatch, controller, [True, False, True, False])
    check_controller_reaches_screen(sw)
    assert controller.pressed == ["HOME", "HOME", "HOME"]


def test_check_raises_after_one_press_when_screen_never_changes_after_first_press(
    sw: Any, controller: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """第一次按完画面一直不变：抛 DeviceCheckError，只按了一次 HOME。"""
    install_home_shown(monkeypatch, controller, [False])
    with pytest.raises(DeviceCheckError):
        check_controller_reaches_screen(sw)
    assert controller.pressed == ["HOME"]


def test_check_raises_when_screen_never_returns_after_second_press(
    sw: Any, controller: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """第二次按完画面一直不回到原来的状态：抛 DeviceCheckError，按了两次 HOME。"""
    install_home_shown(monkeypatch, controller, [False, True])
    with pytest.raises(DeviceCheckError):
        check_controller_reaches_screen(sw)
    assert controller.pressed == ["HOME", "HOME"]

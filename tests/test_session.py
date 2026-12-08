"""control_switch.session：Session 把配置、当前步骤、这一局的截图、通知和三个设备放在一起。

设备用 tests/conftest.py 的假 Screen、假 Controller、假 Memory，放进 Devices 传给 Session。
Session 不转发按键和取图（用 sw.controller.click、sw.screen.pixel_peek），也不关设备（用 close_devices，
测试在 tests/device/test_factory.py）。
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from control_switch.clients import Log, Notifier
from control_switch.config import BaseConfig
from control_switch.device import Devices
from control_switch.session import Session

ScreenFactory = Callable[..., Any]
MemoryFactory = Callable[..., Any]


def test_attributes_are_what_was_passed_in(
    make_screen: ScreenFactory, make_memory: MemoryFactory, controller: Any, tmp_path: Path
) -> None:
    """config、switch、log、screen、controller、memory 就是传进来的对象，notifier 是 Notifier。"""
    config = BaseConfig()
    screen = make_screen([b"img"])
    memory = make_memory()
    log = Log(tmp_path)
    session = Session(config, "lite", Devices(screen, controller, memory), log)
    assert session.config is config
    assert session.switch == "lite"
    assert session.log is log
    assert session.screen is screen
    assert session.controller is controller
    assert session.memory is memory
    assert isinstance(session.notifier, Notifier)


def test_controller_and_screen_are_used_directly_through_the_session(
    make_screen: ScreenFactory, make_memory: MemoryFactory, controller: Any, tmp_path: Path
) -> None:
    """sw.controller.click 按的键记在传进来的 controller 上，sw.screen.pixel_peek 返回传进来的 Screen 给的图。"""
    session = Session(
        BaseConfig(),
        "lite",
        Devices(make_screen([b"first", b"second"]), controller, make_memory()),
        Log(tmp_path),
    )
    session.controller.click("A", 0.5)
    assert controller.pressed == ["A"]
    assert controller.delays == [0.5]
    assert session.screen.pixel_peek() == b"first"
    assert session.screen.pixel_peek() == b"second"


def test_step_starts_as_first_step_and_frames_as_empty_list(
    make_screen: ScreenFactory, make_memory: MemoryFactory, controller: Any, tmp_path: Path
) -> None:
    """step 初始是 FIRST_STEP（"initialize"），frames 初始是空列表。"""
    session = Session(
        BaseConfig(),
        "lite",
        Devices(make_screen([b"img"]), controller, make_memory()),
        Log(tmp_path),
    )
    assert session.step == Session.FIRST_STEP == "initialize"
    assert session.frames == []


def test_memory_returns_the_memory_when_given(
    make_screen: ScreenFactory, make_memory: MemoryFactory, controller: Any, tmp_path: Path
) -> None:
    """memory 给了就能用：取 memory 拿到它，peek 读到假 Memory 给的字节。"""
    memory = make_memory(data={0x10: b"\x01\x02"})
    session = Session(
        BaseConfig(), "lite", Devices(make_screen([b"img"]), controller, memory), Log(tmp_path)
    )
    assert session.memory.peek(0x10, 2) == b"\x01\x02"


def test_memory_raises_runtime_error_when_none(
    make_screen: ScreenFactory, controller: Any, tmp_path: Path
) -> None:
    """memory 给 None：取 memory 抛 RuntimeError。"""
    session = Session(
        BaseConfig(), "lite", Devices(make_screen([b"img"]), controller, None), Log(tmp_path)
    )
    with pytest.raises(RuntimeError):
        _ = session.memory


def test_has_memory_is_false_when_memory_device_is_none(
    make_screen: ScreenFactory, controller: Any, tmp_path: Path
) -> None:
    """Devices 的 memory 是 None：has_memory 是 False。"""
    session = Session(
        BaseConfig(), "lite", Devices(make_screen([b"img"]), controller, None), Log(tmp_path)
    )
    assert session.has_memory is False


def test_has_memory_is_true_when_memory_device_is_given(
    make_screen: ScreenFactory, make_memory: MemoryFactory, controller: Any, tmp_path: Path
) -> None:
    """Devices 的 memory 不是 None：has_memory 是 True。"""
    session = Session(
        BaseConfig(),
        "lite",
        Devices(make_screen([b"img"]), controller, make_memory()),
        Log(tmp_path),
    )
    assert session.has_memory is True


def test_notifier_is_created_with_webhook_url_from_config_and_switch_name(
    make_screen: ScreenFactory,
    make_memory: MemoryFactory,
    controller: Any,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Notifier 换成记下参数的假类：不传 notifier 时，建 Session 后它收到的 webhook_url 是 config 里的
    DISCORD_WEBHOOK_URL，name 是机器名。
    """
    received: list[tuple[str | None, str | None]] = []

    class RecordingNotifier:
        def __init__(self, webhook_url: str | None = None, name: str | None = None) -> None:
            received.append((webhook_url, name))

    monkeypatch.setattr("control_switch.session.Notifier", RecordingNotifier)
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "http://hook.invalid/x")
    devices = Devices(make_screen([b"img"]), controller, make_memory())
    session = Session(BaseConfig(), "lite", devices, Log(tmp_path))
    assert received == [("http://hook.invalid/x", "lite")]
    assert isinstance(session.notifier, RecordingNotifier)


def test_given_notifier_is_used_as_is(
    make_screen: ScreenFactory,
    make_memory: MemoryFactory,
    controller: Any,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """传了 notifier：sw.notifier 就是它，不再另建 Notifier。"""
    created: list[object] = []

    def forbidden(*args: Any, **kwargs: Any) -> None:
        created.append(args)

    monkeypatch.setattr("control_switch.session.Notifier", forbidden)
    notifier = Notifier(webhook_url=None, name="lite")
    devices = Devices(make_screen([b"img"]), controller, make_memory())
    session = Session(BaseConfig(), "lite", devices, Log(tmp_path), notifier)
    assert session.notifier is notifier
    assert created == []

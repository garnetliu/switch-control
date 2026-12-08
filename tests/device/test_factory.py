"""control_switch.device.factory：按 switches.toml 创建设备，关设备。

create_devices(机器名) 读机器配置：tests/conftest.py 的 use_machine 把一台机器的配置写成临时的 switches.toml
并让 Machine.FILE 指向它。
control_switch.device.factory 里的 connect_botbase、open_serial_pad、open_capture_card 换成返回假设备的函数，
并记下被调了几次、收到的 Machine。
"""

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest
import usb.core

from control_switch.device import (
    Controller,
    DeviceCheckError,
    Devices,
    Memory,
    Screen,
    SwitchesError,
    close_devices,
    create_devices,
    open_capture_card_for,
)
from control_switch.device.switches import Machine

MemoryFactory = Callable[..., Any]
UseMachine = Callable[..., str]


class Connects:
    """假的 connect_botbase：记下被调的次数，每次都返回同一个假设备。"""

    def __init__(self, botbase: Any) -> None:
        self.botbase = botbase
        self.calls = 0
        self.machines: list[Machine] = []

    def __call__(self, machine: Machine) -> Any:
        self.calls += 1
        self.machines.append(machine)
        return self.botbase


@pytest.fixture
def connects(monkeypatch: pytest.MonkeyPatch, make_memory: MemoryFactory) -> Connects:
    """把 control_switch.device.factory.connect_botbase 换成假的。"""
    fake = Connects(make_memory())
    monkeypatch.setattr("control_switch.device.factory.connect_botbase", fake)
    return fake


def test_all_botbase_connects_once_and_shares_one_object(
    connects: Connects, use_machine: UseMachine
) -> None:
    """三项都是 botbase：只连接一次，screen、controller、memory 是同一个对象。"""
    devices = create_devices(use_machine({}))
    assert isinstance(devices, Devices)
    assert connects.calls == 1
    assert devices.screen is connects.botbase
    assert devices.controller is connects.botbase
    assert devices.memory is connects.botbase


def test_memory_none_gives_none_memory_and_shares_the_other_two(
    connects: Connects, use_machine: UseMachine
) -> None:
    """MEMORY=none：memory 是 None，screen 和 controller 是同一个对象，只连接一次。"""
    devices = create_devices(use_machine({"memory": "none"}))
    assert devices.memory is None
    assert devices.screen is connects.botbase
    assert devices.controller is devices.screen
    assert connects.calls == 1


class Opens:
    """假的 open_serial_pad：记下被调的次数，每次都返回同一个假按键设备。可以设成调用时抛错。"""

    def __init__(self, pad: Any, error: Exception | None = None) -> None:
        self.pad = pad
        self.error = error
        self.calls = 0

    def __call__(self, machine: Machine) -> Any:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.pad


@pytest.fixture
def opens(monkeypatch: pytest.MonkeyPatch, controller: Any) -> Opens:
    """把 control_switch.device.factory.open_serial_pad 换成返回假按键设备的函数。"""
    fake = Opens(controller)
    monkeypatch.setattr("control_switch.device.factory.open_serial_pad", fake)
    return fake


class Captures:
    """假的 open_capture_card：记下被调的次数，每次都返回同一个假取图设备。可以设成调用时抛错。"""

    def __init__(self, card: Any, error: Exception | None = None) -> None:
        self.card = card
        self.error = error
        self.calls = 0

    def __call__(self, machine: Machine) -> Any:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.card


@pytest.fixture
def captures(
    monkeypatch: pytest.MonkeyPatch, make_screen: Callable[[Sequence[bytes]], Any]
) -> Captures:
    """把 control_switch.device.factory.open_capture_card 换成返回假取图设备的函数。"""
    fake = Captures(make_screen([b"x"]))
    monkeypatch.setattr("control_switch.device.factory.open_capture_card", fake)
    return fake


def test_controller_serial_uses_pad_for_controller_and_botbase_for_the_rest(
    connects: Connects, opens: Opens, use_machine: UseMachine
) -> None:
    """CONTROLLER=serial：controller 是 open_serial_pad 返回的对象，
    screen、memory 是 botbase 的同一个对象，botbase 只连一次。
    """
    devices = create_devices(use_machine({"controller": "serial"}))
    assert opens.calls == 1
    assert devices.controller is opens.pad
    assert devices.screen is connects.botbase
    assert devices.memory is connects.botbase
    assert connects.calls == 1


def test_controller_serial_with_memory_none_gives_none_memory(
    connects: Connects, opens: Opens, use_machine: UseMachine
) -> None:
    """CONTROLLER=serial 加 MEMORY=none：memory 是 None，controller 仍是单片机。"""
    devices = create_devices(use_machine({"controller": "serial", "memory": "none"}))
    assert devices.memory is None
    assert devices.controller is opens.pad
    assert devices.screen is connects.botbase


def test_screen_capture_with_controller_serial_uses_capture_pad_and_botbase_memory(
    connects: Connects, opens: Opens, captures: Captures, use_machine: UseMachine
) -> None:
    """SCREEN=capture 加 CONTROLLER=serial：screen 是 open_capture_card 返回的对象，
    controller 是 open_serial_pad 返回的对象，memory 是 botbase，各打开一次。
    """
    devices = create_devices(use_machine({"screen": "capture", "controller": "serial"}))
    assert devices.screen is captures.card
    assert devices.controller is opens.pad
    assert devices.memory is connects.botbase
    assert (captures.calls, opens.calls, connects.calls) == (1, 1, 1)


def test_open_serial_pad_device_check_error_is_raised_as_is_without_connecting(
    connects: Connects, monkeypatch: pytest.MonkeyPatch, use_machine: UseMachine
) -> None:
    """open_serial_pad 抛 DeviceCheckError：原样抛出（同一个对象），connect_botbase 没被调。"""
    original = DeviceCheckError("按键：串口 /dev/x 打不开")
    monkeypatch.setattr("control_switch.device.factory.open_serial_pad", Opens(None, original))
    with pytest.raises(DeviceCheckError) as error:
        create_devices(use_machine({"controller": "serial"}))
    assert error.value is original
    assert connects.calls == 0


def test_botbase_failure_closes_opened_pad_once_and_raises_device_check_error(
    monkeypatch: pytest.MonkeyPatch, opens: Opens, controller: Any, use_machine: UseMachine
) -> None:
    """connect_botbase 抛 ConnectionError：open_serial_pad 返回的设备被关了一次，
    抛的是 DeviceCheckError。
    """

    def refuse(machine: Machine) -> Any:
        raise ConnectionError("连不上")

    monkeypatch.setattr("control_switch.device.factory.connect_botbase", refuse)
    with pytest.raises(DeviceCheckError):
        create_devices(use_machine({"controller": "serial"}))
    assert controller.close_calls == 1


@pytest.mark.parametrize(("connection", "label"), [("usb", "USB"), ("wifi", "WiFi")])
def test_connect_failure_raises_device_check_error_naming_botbase_and_connection(
    monkeypatch: pytest.MonkeyPatch, connection: str, label: str, use_machine: UseMachine
) -> None:
    """connect_botbase 抛 ConnectionError：create_devices 抛 DeviceCheckError，
    报错里有 botbase 和连接方式（USB 或 WiFi）。
    """

    def refuse(machine: Machine) -> Any:
        raise ConnectionError("连不上")

    monkeypatch.setattr("control_switch.device.factory.connect_botbase", refuse)
    with pytest.raises(DeviceCheckError) as error:
        create_devices(use_machine({"connection": connection}))
    message = str(error.value)
    assert "botbase" in message
    assert label in message


def test_botbase_value_error_still_closes_opened_pad(
    monkeypatch: pytest.MonkeyPatch, opens: Opens, controller: Any, use_machine: UseMachine
) -> None:
    """防止：connect_botbase 抛的不是 OSError 而是 ValueError（比如建连接前参数不对），
    已经打开的单片机没被关。

    约定：「连 botbase 失败时，先把已经打开的单片机关掉再抛错」，没有限定异常类型。
    """

    def bad_value(machine: Machine) -> Any:
        raise ValueError("参数不对")

    monkeypatch.setattr("control_switch.device.factory.connect_botbase", bad_value)
    with pytest.raises(ValueError, match="参数不对"):
        create_devices(use_machine({"controller": "serial"}))
    assert opens.calls == 1
    assert controller.close_calls == 1


def test_wifi_botbase_without_ip_raises_switches_error_before_opening_any_device(
    connects: Connects, opens: Opens, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """controller 是 serial、connection 是 wifi 但机器配置没写 ip：读配置时就抛 SwitchesError，
    单片机、botbase 都没打开（原来是连 botbase 时才抛 ValueError，要回头关单片机）。
    """
    path = tmp_path / "switches.toml"
    path.write_text(
        '[switch.test]\ncontroller = "serial"\nserial_port = "/dev/x"\nport = 6000\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(Machine, "FILE", path)
    with pytest.raises(SwitchesError, match="ip"):
        create_devices("test")
    assert opens.calls == 0
    assert connects.calls == 0


def test_botbase_no_usb_backend_still_closes_opened_pad(
    monkeypatch: pytest.MonkeyPatch, opens: Opens, controller: Any, use_machine: UseMachine
) -> None:
    """防止：USB 连接没装 libusb 时 connect_botbase 抛 usb.core.NoBackendError
    （继承 ValueError，不是 OSError），已经打开的单片机没被关。
    """

    def no_backend(machine: Machine) -> Any:
        raise usb.core.NoBackendError("No backend available")

    monkeypatch.setattr("control_switch.device.factory.connect_botbase", no_backend)
    with pytest.raises(ValueError):
        create_devices(use_machine({"controller": "serial", "connection": "usb"}))
    assert controller.close_calls == 1


def test_botbase_failure_with_serial_names_only_screen_and_memory(
    monkeypatch: pytest.MonkeyPatch, opens: Opens, use_machine: UseMachine
) -> None:
    """CONTROLLER=serial 时 botbase 连不上：报错开头是「取图、内存」，不含「按键」。"""

    def refuse(machine: Machine) -> Any:
        raise ConnectionError("连不上")

    monkeypatch.setattr("control_switch.device.factory.connect_botbase", refuse)
    with pytest.raises(DeviceCheckError) as error:
        create_devices(use_machine({"controller": "serial"}))
    assert str(error.value).startswith("取图、内存：")


def test_screen_capture_returns_the_opened_card_as_screen(
    connects: Connects, captures: Captures, use_machine: UseMachine
) -> None:
    """SCREEN=capture：screen 是 open_capture_card 返回的对象，且只打开一次。"""
    devices = create_devices(use_machine({"screen": "capture"}))
    assert devices.screen is captures.card
    assert captures.calls == 1


def test_screen_capture_with_botbase_controller_and_memory_shares_one_botbase(
    connects: Connects, captures: Captures, use_machine: UseMachine
) -> None:
    """SCREEN=capture，按键、内存是 botbase：controller、memory 是同一个 botbase 对象，只连一次。"""
    devices = create_devices(use_machine({"screen": "capture"}))
    assert devices.controller is connects.botbase
    assert devices.memory is connects.botbase
    assert connects.calls == 1


def test_screen_capture_serial_memory_none_does_not_connect_botbase(
    connects: Connects, opens: Opens, captures: Captures, use_machine: UseMachine
) -> None:
    """SCREEN=capture、CONTROLLER=serial、MEMORY=none：connect_botbase 没被调，memory 是 None。"""
    devices = create_devices(
        use_machine({"screen": "capture", "controller": "serial", "memory": "none"})
    )
    assert connects.calls == 0
    assert devices.memory is None
    assert devices.screen is captures.card
    assert devices.controller is opens.pad


def test_open_capture_card_device_check_error_is_raised_as_is_without_opening_pad_or_botbase(
    connects: Connects, opens: Opens, monkeypatch: pytest.MonkeyPatch, use_machine: UseMachine
) -> None:
    """open_capture_card 抛 DeviceCheckError：原样抛出（同一个对象），
    open_serial_pad、connect_botbase 都没被调。
    """
    original = DeviceCheckError("取图：采集卡打不开（capture_device = 0）")
    monkeypatch.setattr("control_switch.device.factory.open_capture_card", Captures(None, original))
    with pytest.raises(DeviceCheckError) as error:
        create_devices(use_machine({"screen": "capture", "controller": "serial"}))
    assert error.value is original
    assert opens.calls == 0
    assert connects.calls == 0


def test_open_serial_pad_failure_closes_capture_card_once_without_connecting(
    connects: Connects, captures: Captures, monkeypatch: pytest.MonkeyPatch, use_machine: UseMachine
) -> None:
    """SCREEN=capture、CONTROLLER=serial，open_serial_pad 抛 DeviceCheckError：
    采集卡被关了一次，connect_botbase 没被调，错误原样抛出。
    """
    original = DeviceCheckError("按键：串口 /dev/x 打不开")
    monkeypatch.setattr("control_switch.device.factory.open_serial_pad", Opens(None, original))
    with pytest.raises(DeviceCheckError) as error:
        create_devices(use_machine({"screen": "capture", "controller": "serial"}))
    assert error.value is original
    assert captures.card.close_calls == 1
    assert connects.calls == 0


@pytest.mark.parametrize("controller_kind", ["botbase", "serial"])
def test_botbase_failure_closes_capture_card_and_pad_once_each(
    monkeypatch: pytest.MonkeyPatch,
    captures: Captures,
    opens: Opens,
    controller: Any,
    controller_kind: str,
    use_machine: UseMachine,
) -> None:
    """SCREEN=capture，connect_botbase 抛 ConnectionError：采集卡被关了一次，
    用了单片机时单片机也被关了一次，抛的是 DeviceCheckError。
    """

    def refuse(machine: Machine) -> Any:
        raise ConnectionError("连不上")

    monkeypatch.setattr("control_switch.device.factory.connect_botbase", refuse)
    with pytest.raises(DeviceCheckError):
        create_devices(use_machine({"screen": "capture", "controller": controller_kind}))
    assert captures.card.close_calls == 1
    assert controller.close_calls == (1 if controller_kind == "serial" else 0)


def test_create_devices_passes_the_machine_loaded_for_the_switch_name(
    connects: Connects, opens: Opens, use_machine: UseMachine
) -> None:
    """create_devices(机器名)：open_serial_pad、connect_botbase 收到的是 Machine，里面是 switches.toml 里这台机器的配置。"""
    devices = create_devices(use_machine({"controller": "serial", "port": 6001}))
    assert devices.controller is opens.pad
    assert len(connects.machines) == 1
    machine = connects.machines[0]
    assert machine.switch == "test"
    assert machine.controller == "serial"
    assert machine.port == 6001


def test_create_devices_with_unknown_machine_name_raises_switches_error(
    use_machine: UseMachine,
) -> None:
    """机器名不在 switches.toml 里：抛 SwitchesError，报错里有这个名字。"""
    use_machine({})
    with pytest.raises(SwitchesError, match="bedroom"):
        create_devices("bedroom")


# ---------- open_capture_card_for ----------


def test_open_capture_card_for_returns_the_opened_card_without_connecting_anything_else(
    connects: Connects, opens: Opens, captures: Captures, use_machine: UseMachine
) -> None:
    """screen 是 capture：返回 open_capture_card 返回的对象，只打开了采集卡，没连 botbase、没开单片机。"""
    card = open_capture_card_for(use_machine({"screen": "capture", "controller": "serial"}))
    assert card is captures.card
    assert captures.calls == 1
    assert connects.calls == 0
    assert opens.calls == 0


def test_open_capture_card_for_raises_when_screen_is_not_capture(
    captures: Captures, use_machine: UseMachine
) -> None:
    """screen 不是 capture（是 botbase）：抛 DeviceCheckError，报错里有「取图」和 capture，采集卡没打开。"""
    with pytest.raises(DeviceCheckError, match="取图.*capture"):
        open_capture_card_for(use_machine({"screen": "botbase"}))
    assert captures.calls == 0


# ---------- close_devices ----------


class AllInOne(Screen, Controller, Memory):
    """像 Botbase 那样一个对象同时当 Screen、Controller、Memory 用，记下 close() 调了几次。"""

    def __init__(self) -> None:
        self.close_calls = 0

    def pixel_peek(self) -> bytes:
        return b""

    def click(self, button: str, delay: float = 0.15) -> None:
        pass

    def stick(self, side: str, x: int, y: int, hold: float) -> None:
        pass

    def press(self, button: str) -> None:
        pass

    def release(self, button: str) -> None:
        pass

    def press_stick(self, side: str, x: int, y: int) -> None:
        pass

    def release_stick(self, side: str) -> None:
        pass

    def title_id(self) -> str:
        return ""

    def peek(self, offset: int, size: int) -> bytes:
        return b""

    def poke(self, offset: int, data: bytes) -> None:
        pass

    def pointer_all(self, jumps: list[int]) -> int:
        return 0

    def peek_absolute(self, address: int, size: int) -> bytes:
        return b""

    def poke_absolute(self, address: int, data: bytes) -> None:
        pass

    def close(self) -> None:
        self.close_calls += 1


def test_close_devices_closes_shared_object_once() -> None:
    """三个设备是同一个对象：只关一次。"""
    shared = AllInOne()
    close_devices(Devices(shared, shared, shared))
    assert shared.close_calls == 1


def test_close_devices_closes_three_different_objects_once_each(
    make_screen: Callable[[Sequence[bytes]], Any], make_memory: MemoryFactory, controller: Any
) -> None:
    """三个设备是三个不同的对象：各关一次。"""
    screen = make_screen([b"img"])
    memory = make_memory()
    close_devices(Devices(screen, controller, memory))
    assert (screen.close_calls, controller.close_calls, memory.close_calls) == (1, 1, 1)


def test_close_devices_closes_object_shared_by_screen_and_controller_once_and_memory_once(
    make_memory: MemoryFactory,
) -> None:
    """screen 和 controller 是同一个对象、memory 是另一个：两个对象各关一次。"""
    shared = AllInOne()
    memory = make_memory()
    close_devices(Devices(shared, shared, memory))
    assert shared.close_calls == 1
    assert memory.close_calls == 1


def test_close_devices_with_none_memory_closes_the_other_two(
    make_screen: Callable[[Sequence[bytes]], Any], controller: Any
) -> None:
    """memory 是 None：不出错，screen 和 controller 照常各关一次。"""
    screen = make_screen([b"img"])
    close_devices(Devices(screen, controller, None))
    assert screen.close_calls == 1
    assert controller.close_calls == 1

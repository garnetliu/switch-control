"""按 src/control_switch/switches.toml 创建设备：选了 botbase 的共用同一个 Botbase，只连接一次。"""

from collections.abc import Collection

from .base import Controller, Devices, Screen
from .botbase import Botbase, connect_botbase
from .capture_card import CaptureCard, open_capture_card
from .check import check_memory_required
from .errors import DeviceCheckError
from .serial_pad import open_serial_pad
from .switches import Machine


def create_devices(switch: str, requires: Collection[str]) -> Devices:
    """读 switch 这台机器的配置，创建设备。

    requires 是脚本要的设备：要读内存而这台机器的 memory 是 none 时，不连任何设备直接抛 DeviceCheckError。
    打开顺序：采集卡、单片机、botbase；后面的失败时先把前面已经打开的关掉再抛错。
    取图、按键、内存都不用 botbase 时不连 botbase。
    """
    machine = Machine.load(switch)
    # 只看配置就知道缺读内存的设备时，一个设备都不连
    check_memory_required(requires, machine.memory != "none")
    opened: list[Screen | Controller] = []
    try:
        screen = open_capture_card(machine) if machine.screen == "capture" else None
        if screen is not None:
            opened.append(screen)
        controller = open_serial_pad(machine) if machine.controller == "serial" else None
        if controller is not None:
            opened.append(controller)
        botbase = _connect_if_used(machine)
    except BaseException:
        for device in opened:
            device.close()
        raise
    return Devices(
        screen or _required(botbase),
        controller or _required(botbase),
        None if machine.memory == "none" else _required(botbase),
    )


def _required(botbase: Botbase | None) -> Botbase:
    assert botbase is not None
    return botbase


def _connect_if_used(machine: Machine) -> Botbase | None:
    """取图、按键、内存里有用 botbase 的才连，连不上抛 DeviceCheckError，报错开头写明是哪几样在用它。"""
    if not machine.uses_botbase:
        return None
    try:
        return connect_botbase(machine)
    except OSError as error:
        used = [
            label
            for label, value in (
                ("取图", machine.screen),
                ("按键", machine.controller),
                ("内存", machine.memory),
            )
            if value == "botbase"
        ]
        way = "USB" if machine.connection == "usb" else "WiFi"
        raise DeviceCheckError(f"{'、'.join(used)}：botbase（{way}）连接失败：{error}") from error


def open_capture_card_for(switch: str) -> CaptureCard:
    """只打开 switch 这台机器的采集卡，不连别的设备；配置里取图不是 capture 时抛 DeviceCheckError。

    给只看画面的脚本用（scripts/view_capture.py）。
    """
    machine = Machine.load(switch)
    if machine.screen != "capture":
        raise DeviceCheckError(f"取图：这台机器的 screen 是 {machine.screen}，不是 capture")
    return open_capture_card(machine)


def close_devices(devices: Devices) -> None:
    """关闭设备：几样共用同一个对象（botbase）的只关一次，没有的跳过。"""
    closed: list[object] = []
    for device in devices:
        if device is None or any(device is done for done in closed):
            continue
        closed.append(device)
        device.close()

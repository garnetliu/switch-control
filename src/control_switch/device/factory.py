"""按 src/control_switch/switches.toml 创建设备：选了 botbase 的共用同一个 Botbase，只连接一次。"""

from collections.abc import Collection
from typing import NamedTuple

from .base import Controller, Memory, Screen
from .botbase import Botbase, connect_botbase
from .capture_card import open_capture_card
from .check import DeviceCheckError, check_requires
from .serial_pad import open_serial_pad
from .switches import Machine, load_machine


class Devices(NamedTuple):
    """取图、按键、读写内存的设备，memory 没有配置时是 None。"""

    screen: Screen
    controller: Controller
    memory: Memory | None


def create_devices(switch: str, requires: Collection[str]) -> Devices:
    """读 switch 这台机器的配置，创建设备。

    requires 是脚本要的设备：要读内存而这台机器的 memory 是 none 时，不连任何设备直接抛 DeviceCheckError。
    打开顺序：采集卡、单片机、botbase；后面的失败时先把前面已经打开的关掉再抛错。
    取图、按键、内存都不用 botbase 时不连 botbase。
    """
    machine = load_machine(switch)
    check_requires(machine, requires)
    opened: list[Screen | Controller] = []
    try:
        screen = open_capture_card(machine) if machine.screen == "capture" else None
        if screen is not None:
            opened.append(screen)
        controller = open_serial_pad(machine) if machine.controller == "serial" else None
        if controller is not None:
            opened.append(controller)
        used = [
            label
            for label, value in (
                ("取图", machine.screen),
                ("按键", machine.controller),
                ("内存", machine.memory),
            )
            if value == "botbase"
        ]
        botbase = _connect_if_used(machine, used)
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


def _connect_if_used(machine: Machine, used: list[str]) -> Botbase | None:
    if not used:
        return None
    try:
        return connect_botbase(machine)
    except OSError as error:
        way = "USB" if machine.connection == "usb" else "WiFi"
        raise DeviceCheckError(f"{'、'.join(used)}：botbase（{way}）连接失败：{error}") from error

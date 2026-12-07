"""启动时检查设备：脚本要的设备有没有、取图能不能用、前台是不是这个脚本的游戏。"""

import logging
from collections.abc import Collection

from control_switch.verify import ImageChecker

from .base import Devices
from .errors import DeviceCheckError


def check_memory_required(requires: Collection[str], has_memory: bool) -> None:
    """脚本要读内存（requires 里有 memory）而这台机器没有读内存的设备时抛 DeviceCheckError。"""
    if "memory" in requires and not has_memory:
        raise DeviceCheckError(
            "内存：这个脚本要读内存，src/control_switch/switches.toml 里这台机器的 memory 不能是 none"
        )


def check_devices(
    devices: Devices, requires: Collection[str], title_ids: Collection[str] | None
) -> None:
    """按顺序检查设备，遇到第一个不通过的抛 DeviceCheckError。

    按键能不能用，create_devices 连接时就确认了，这里不再检查。
    title_ids 是 None 时不检查前台游戏。
    """
    check_memory_required(requires, devices.memory is not None)
    _check_screen(devices)
    if devices.memory is not None and title_ids is not None:
        _check_game(devices, title_ids)


def _check_screen(devices: Devices) -> None:
    try:
        data = devices.screen.pixel_peek()
    except Exception as error:
        raise DeviceCheckError(f"取图：取不到画面：{error}") from error
    try:
        image = ImageChecker(data)
    except ValueError as error:
        raise DeviceCheckError("取图：取到的内容是空的或者不是图片") from error
    height, width = image.bgr.shape[:2]
    # 宽高比和 16:9 差多少以内算 16:9
    aspect_tolerance = 0.01
    if abs(width / height - 16 / 9) > aspect_tolerance:
        raise DeviceCheckError(f"取图：画面不是 16:9，实际是 {width}x{height}")
    if image.is_black():
        logging.warning("取图：画面全黑，可能没有画面输出")


def _check_game(devices: Devices, title_ids: Collection[str]) -> None:
    assert devices.memory is not None
    try:
        raw = devices.memory.title_id()
    except Exception as error:
        raise DeviceCheckError(f"内存：读不到前台游戏的 Title ID：{error}") from error
    title_id = raw.strip().upper()
    if not title_id:
        raise DeviceCheckError("内存：没有游戏在运行")
    if title_id not in title_ids:
        raise DeviceCheckError(f"内存：前台不是这个脚本的游戏（Title ID {title_id}）")

"""swsh/lair 的 REQUIRES：没破解的机器也能跑，所以不要求 memory。"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from control_switch.actions import check_devices
from control_switch.device import Devices
from control_switch.games.registry import load_script

ROUTE = (
    Path(__file__).resolve().parents[3] / "images" / "路线上的界面-要走哪条路.jpg"
).read_bytes()


def test_lair_requires_has_no_memory() -> None:
    """REQUIRES 是 {"screen", "controller"}，里面没有 memory。"""
    requires = load_script("swsh/lair").REQUIRES
    assert "memory" not in requires
    assert requires == frozenset({"screen", "controller"})


def test_lair_requires_passes_check_on_machine_without_memory(
    make_screen: Callable[..., Any], controller: Any
) -> None:
    """没有读内存的设备（memory 是 None）的机器，按 swsh/lair 的 REQUIRES 和 TITLE_IDS 做启动检查，不抛 DeviceCheckError。"""
    script = load_script("swsh/lair")
    devices = Devices(make_screen([ROUTE]), controller, None)
    check_devices(devices, script.REQUIRES, script.TITLE_IDS)

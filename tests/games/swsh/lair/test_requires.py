"""swsh/lair 的 REQUIRES：没破解的机器也能跑，所以不要求 memory。"""

from control_switch.device.check import check_requires
from control_switch.games.registry import load_script
from control_switch.settings import build_settings


def test_lair_requires_has_no_memory() -> None:
    """REQUIRES 是 {"screen", "controller"}，里面没有 memory。"""
    requires = load_script("swsh/lair").REQUIRES
    assert "memory" not in requires
    assert requires == frozenset({"screen", "controller"})


def test_lair_requires_passes_check_on_machine_without_memory() -> None:
    """memory 是 none 的机器按 swsh/lair 的 REQUIRES 检查，不抛 DeviceCheckError。"""
    check_requires(build_settings({"memory": "none"}), load_script("swsh/lair").REQUIRES)

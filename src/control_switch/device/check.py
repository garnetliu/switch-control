"""创建设备之前的检查：脚本要的设备，这台机器的配置里有没有。"""

from collections.abc import Collection

from .errors import DeviceCheckError


def check_memory_required(requires: Collection[str], has_memory: bool) -> None:
    """脚本要读内存（requires 里有 memory）而这台机器没有读内存的设备时抛 DeviceCheckError。"""
    if "memory" in requires and not has_memory:
        raise DeviceCheckError(
            "内存：这个脚本要读内存，src/control_switch/switches.toml 里这台机器的 memory 不能是 none"
        )

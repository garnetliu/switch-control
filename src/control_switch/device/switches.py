"""读 src/control_switch/switches.toml：每台 Switch 用什么设备。只在 device 里用，外面只拿创建好的设备。"""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import tomlkit
from tomlkit.exceptions import TOMLKitError


class SwitchesError(ValueError):
    """src/control_switch/switches.toml 写错了：缺了要写的项、值不对、有不认识的项。"""


@dataclass(frozen=True)
class Machine:
    """一台机器的设备配置。各项的写法见 README「机器配置」。"""

    # 这台机器在 src/control_switch/switches.toml 里的名字
    switch: str
    # 画面、按键、内存各自用哪种设备
    screen: str
    controller: str
    memory: str
    # 连接 Switch：wifi 或 usb，wifi 要 ip 和端口
    connection: str
    ip: str | None
    port: int | None
    # 单片机的串口路径和波特率，controller = "serial" 时用
    serial_port: str | None
    serial_baud: int
    # 采集卡在 OpenCV 里的序号，screen = "capture" 时用
    capture_device: int


def switches_file() -> Path:
    """src/control_switch/switches.toml 的位置。"""
    return Path(__file__).resolve().parents[1] / "switches.toml"


def load_machine(switch: str, path: Path | None = None) -> Machine:
    """按机器名读 [switch.名字]。"""
    path = path or switches_file()
    return build_machine(_machine(_read(path), switch, path), switch=switch)


def capture_device(switch: str, path: Path | None = None) -> int:
    """这台机器的采集卡在 OpenCV 里的序号，不写是 0。"""
    return load_machine(switch, path).capture_device


def build_machine(table: Mapping[str, Any], *, switch: str = "") -> Machine:
    """用一台机器的配置拼出 Machine，写错的项抛 SwitchesError。switch 是机器的名字，用在报错里。"""
    where = f"[switch.{switch}]"
    _check_keys(
        table,
        {
            "connection",
            "mac",
            "ip",
            "port",
            "screen",
            "controller",
            "memory",
            "capture_device",
            "serial_port",
            "serial_baud",
        },
        where,
    )
    serial_baud = _integer(table, "serial_baud", where)
    capture_device = _integer(table, "capture_device", where)
    return Machine(
        switch=switch,
        screen=_choice(table, "screen", ("botbase", "capture"), where),
        controller=_choice(table, "controller", ("botbase", "serial"), where),
        memory=_choice(table, "memory", ("botbase", "none"), where),
        connection=_choice(table, "connection", ("wifi", "usb"), where),
        ip=_text(table, "ip", where),
        port=_integer(table, "port", where),
        serial_port=_text(table, "serial_port", where),
        serial_baud=9600 if serial_baud is None else serial_baud,
        capture_device=0 if capture_device is None else capture_device,
    )


def _read(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise SwitchesError(
            f"没有 {path}，照着仓库里的 src/control_switch/switches.toml 写好机器和脚本"
        )
    try:
        return tomlkit.parse(path.read_text(encoding="utf-8")).unwrap()
    except TOMLKitError as error:
        raise SwitchesError(f"{path.name} 格式不对：{error}") from None


def _machine(document: Mapping[str, Any], switch: str, path: Path) -> Mapping[str, Any]:
    machines = document.get("switch", {})
    if switch not in machines:
        written = "、".join(machines) or "一个都没有"
        raise SwitchesError(f"{path.name} 里没有 [switch.{switch}]，现在写了的机器有：{written}")
    return machines[switch]


def _check_keys(table: Mapping[str, Any], allowed: set[str], where: str) -> None:
    """写了不认识的项就报错，防止拼错名字的项被悄悄忽略。"""
    unknown = sorted(set(table) - allowed)
    if unknown:
        raise SwitchesError(
            f"{where} 里有不认识的项：{'、'.join(unknown)}，可以写 {'、'.join(sorted(allowed))}"
        )


def _choice(table: Mapping[str, Any], key: str, options: tuple[str, ...], where: str) -> str:
    """读一个有固定可选值的项，不分大小写，不写时是第一个。"""
    value = table.get(key, options[0])
    if not isinstance(value, str) or value.lower() not in options:
        raise SwitchesError(f"{where} 的 {key} 写的是 {value!r}，可以写 {'、'.join(options)}")
    return value.lower()


def _text(table: Mapping[str, Any], key: str, where: str) -> str | None:
    value = table.get(key)
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise SwitchesError(f"{where} 的 {key} 要写成带引号的文字，现在是 {value!r}")
    return value


def _integer(table: Mapping[str, Any], key: str, where: str) -> int | None:
    """读一个不小于 0 的整数，不写时是 None。"""
    value = table.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise SwitchesError(f"{where} 的 {key} 要写不小于 0 的整数，现在是 {value!r}")
    return value

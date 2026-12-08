"""读机器配置文件 switches.toml（位置是 Machine.FILE）：每台 Switch 用什么设备。只在 device 里用，外面只拿创建好的设备。"""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar, Literal, get_args

import tomlkit
from tomlkit.exceptions import TOMLKitError

# 每一项可以写的值，第一个是不写时的默认值
ScreenKind = Literal["botbase", "capture"]
ControllerKind = Literal["botbase", "serial"]
MemoryKind = Literal["botbase", "none"]
ConnectionKind = Literal["wifi", "usb"]


class SwitchesError(ValueError):
    """switches.toml 写错了：缺了要写的项、值不对、有不认识的项。"""


@dataclass(frozen=True)
class Machine:
    """一台机器的设备配置。各项的写法见 README「机器配置」。"""

    # 这台机器在 switches.toml 里的名字
    switch: str
    # 画面、按键、内存各自用哪种设备
    screen: ScreenKind
    controller: ControllerKind
    memory: MemoryKind
    # 连接 Switch：wifi 或 usb，wifi 要 ip 和端口
    connection: ConnectionKind
    ip: str | None
    port: int | None
    # 单片机的串口路径和波特率，controller = "serial" 时用
    serial_port: str | None
    serial_baud: int
    # 采集卡在 OpenCV 里的序号，screen = "capture" 时用
    capture_device: int
    # 机器配置文件的位置，每台电脑自己写，不进 git（示例是同目录的 switches.example.toml）
    FILE: ClassVar[Path] = Path(__file__).resolve().parents[1] / "switches.toml"

    @classmethod
    def load(cls, switch: str, path: Path | None = None) -> "Machine":
        """按机器名读 [switch.名字]。"""
        path = path or cls.FILE
        return cls.from_table(cls._table(cls._read(path), switch, path), switch=switch)

    @classmethod
    def from_table(cls, table: Mapping[str, Any], *, switch: str = "") -> "Machine":
        """用一台机器的配置拼出 Machine，写错的项、缺了要写的项抛 SwitchesError。switch 是机器的名字，用在报错里。"""
        where = f"[switch.{switch}]"
        cls._check_keys(
            table,
            {
                "connection",
                # mac 这里不读，只给 scripts/find_switch.py 找 ip 时照着填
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
        serial_baud = cls._integer(table, "serial_baud", where)
        capture_device = cls._integer(table, "capture_device", where)
        machine = cls(
            switch=switch,
            screen=cls._choice(table, "screen", get_args(ScreenKind), where),
            controller=cls._choice(table, "controller", get_args(ControllerKind), where),
            memory=cls._choice(table, "memory", get_args(MemoryKind), where),
            connection=cls._choice(table, "connection", get_args(ConnectionKind), where),
            ip=cls._text(table, "ip", where),
            port=cls._integer(table, "port", where),
            serial_port=cls._text(table, "serial_port", where),
            serial_baud=9600 if serial_baud is None else serial_baud,
            capture_device=0 if capture_device is None else capture_device,
        )
        machine._check_required(where)
        return machine

    @property
    def uses_botbase(self) -> bool:
        """取图、按键、内存里有没有用 botbase 的。一样都不用时不连 botbase。"""
        return "botbase" in (self.screen, self.controller, self.memory)

    def _check_required(self, where: str) -> None:
        """选了某种设备就必须写的项：WiFi 连 botbase 要 ip 和 port，单片机按键要 serial_port。"""
        if self.uses_botbase and self.connection == "wifi":
            if self.ip is None:
                raise SwitchesError(
                    f"{where} 用 WiFi 连 botbase，要写 ip，"
                    f"可以用 /usr/bin/python3 scripts/find_switch.py <mac> 找"
                )
            if self.port is None:
                raise SwitchesError(f"{where} 用 WiFi 连 botbase，要写 port，一般是 6000")
        if self.controller == "serial" and self.serial_port is None:
            raise SwitchesError(f"{where} 的 controller 是 serial，要写 serial_port")

    @staticmethod
    def _read(path: Path) -> dict[str, Any]:
        if not path.exists():
            raise SwitchesError(
                f"没有 {path}，把同目录的 switches.example.toml 复制成 switches.toml，再照自己的接法写好机器"
            )
        try:
            return tomlkit.parse(path.read_text(encoding="utf-8")).unwrap()
        except TOMLKitError as error:
            raise SwitchesError(f"{path.name} 格式不对：{error}") from None

    @staticmethod
    def _table(document: Mapping[str, Any], switch: str, path: Path) -> Mapping[str, Any]:
        machines = document.get("switch", {})
        if switch not in machines:
            written = "、".join(machines) or "一个都没有"
            raise SwitchesError(
                f"{path.name} 里没有 [switch.{switch}]，现在写了的机器有：{written}"
            )
        return machines[switch]

    @staticmethod
    def _check_keys(table: Mapping[str, Any], allowed: set[str], where: str) -> None:
        """写了不认识的项就报错，防止拼错名字的项被悄悄忽略。"""
        unknown = sorted(set(table) - allowed)
        if unknown:
            raise SwitchesError(
                f"{where} 里有不认识的项：{'、'.join(unknown)}，可以写 {'、'.join(sorted(allowed))}"
            )

    @staticmethod
    def _choice(table: Mapping[str, Any], key: str, options: tuple[Any, ...], where: str) -> Any:
        """读一个有固定可选值的项，不分大小写，不写时是第一个。options 是那一项的类型列出的全部值。"""
        value = table.get(key, options[0])
        if not isinstance(value, str) or value.lower() not in options:
            raise SwitchesError(f"{where} 的 {key} 写的是 {value!r}，可以写 {'、'.join(options)}")
        return value.lower()

    @staticmethod
    def _text(table: Mapping[str, Any], key: str, where: str) -> str | None:
        value = table.get(key)
        if value is None or value == "":
            return None
        if not isinstance(value, str):
            raise SwitchesError(f"{where} 的 {key} 要写成带引号的文字，现在是 {value!r}")
        return value

    @staticmethod
    def _integer(table: Mapping[str, Any], key: str, where: str) -> int | None:
        """读一个不小于 0 的整数，不写时是 None。"""
        value = table.get(key)
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise SwitchesError(f"{where} 的 {key} 要写不小于 0 的整数，现在是 {value!r}")
        return value

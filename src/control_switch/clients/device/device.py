"""Device：一台机器的取图、按键、读写内存和这台机器的锁。按机器名读 switches.toml 里这台的配置，打开设备，只创建和关闭，不做检查。"""

import threading
from collections.abc import Mapping, Sequence
from typing import Any, get_args

import tomlkit
from tomlkit.exceptions import TOMLKitError

from control_switch.config import SWITCHES_FILE

from ..errors import DeviceOpenError, SwitchesError
from ..machine_lock import MachineLock
from .botbase import Botbase
from .cancellable import CancellableController, CancellableImageSource, CancellableMemory
from .capture_card import CaptureCard
from .interfaces import (
    ConnectionKind,
    Controller,
    ControllerKind,
    ImageSource,
    Memory,
    MemoryKind,
    ScreenKind,
)
from .serial_pad import SerialPad


class Device:
    """一台机器的取图、按键、读写内存。各项的写法见 README「机器配置」。

    脚本要哪些设备这里不管。memory 在配置里是 none 时是 None。
    """

    # switches.toml 里一台机器可以写的项。mac 这里不读，只给 scripts/find_switch.py 找 ip 时照着填
    _KEYS = frozenset(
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
        }
    )

    switch: str
    # 交出去的取图、按键、内存：每次调用之前看一眼叫停的信号
    image_source: ImageSource
    controller: Controller
    memory: Memory | None

    # 读出来的配置：画面、按键、内存各自用哪种设备
    _screen: ScreenKind
    _controller: ControllerKind
    _memory: MemoryKind
    # 连接 Switch：wifi 或 usb，wifi 要 ip 和端口
    _connection: ConnectionKind
    _ip: str | None
    _port: int | None
    # 单片机的串口路径和波特率，controller = "serial" 时用
    _serial_port: str | None
    _serial_baud: int
    # 采集卡在 OpenCV 里的序号，screen = "capture" 时用
    _capture_device: int

    def __init__(self, switch: str, lock: MachineLock, cancelled: threading.Event):
        """读 switches.toml 里 [switch.<switch>] 的配置，照配置打开设备。

        lock 是这台机器已经拿到的锁，交给 Device 管：打开失败或者 close 时放开。
        cancelled 是叫停的信号：设上之后，取图、按键、读写内存的每次调用都抛 CancelledError，不再发命令。
        配置写错、缺了要写的项抛 SwitchesError，这时还没有打开任何设备。
        打开顺序：采集卡、单片机、botbase；后面的失败时先把前面已经打开的关掉，放开锁，再抛错。
        取图、按键、内存都不用 botbase 时不连 botbase；用的几样共用同一个 Botbase，只连一次。
        """
        self.switch = switch
        self._lock = lock
        self._closed = False
        # 打开了的设备，每个只记一次（几样共用的 botbase 也只一次），关的时候用
        self._opened: list[ImageSource | Controller | Memory] = []
        try:
            self._read_config(self._table())
            image_source, controller, memory = self._open(self._opened)
        except BaseException:
            try:
                self._close_each(self._opened)
            finally:
                lock.release()
            raise
        self.image_source = CancellableImageSource(image_source, cancelled)
        self.controller = CancellableController(controller, cancelled)
        self.memory = None if memory is None else CancellableMemory(memory, cancelled)

    def close(self) -> None:
        """关闭设备，再放开锁：设备关干净了别的运行才能用这台机器。设备关的时候出错，锁也照样放。

        几样共用同一个对象（botbase）的只关一次。叫停之后照样能关。调多次只关一次。
        """
        if self._closed:
            return
        self._closed = True
        try:
            self._close_each(self._opened)
        finally:
            self._lock.release()

    # ---- 读配置 ----

    def _table(self) -> Mapping[str, Any]:
        """读 switches.toml，取出这台机器的那张表。"""
        if not SWITCHES_FILE.exists():
            raise SwitchesError(
                f"没有 {SWITCHES_FILE}，把同目录的 switches.example.toml 复制成 switches.toml，"
                "再照自己的接法写好机器"
            )
        try:
            document = tomlkit.parse(SWITCHES_FILE.read_text(encoding="utf-8")).unwrap()
        except TOMLKitError as error:
            raise SwitchesError(f"{SWITCHES_FILE.name} 格式不对：{error}") from None
        machines = document.get("switch", {})
        if self.switch not in machines:
            written = "、".join(machines) or "一个都没有"
            raise SwitchesError(
                f"{SWITCHES_FILE.name} 里没有 [switch.{self.switch}]，现在写了的机器有：{written}"
            )
        return machines[self.switch]

    def _read_config(self, table: Mapping[str, Any]) -> None:
        """从这台机器的表里取出各项，写错的项、缺了要写的项抛 SwitchesError。"""
        unknown = sorted(set(table) - self._KEYS)
        if unknown:
            raise SwitchesError(
                f"{self._where} 里有不认识的项：{'、'.join(unknown)}，可以写 {'、'.join(sorted(self._KEYS))}"
            )
        self._screen = self._choice(table, "screen", get_args(ScreenKind))
        self._controller = self._choice(table, "controller", get_args(ControllerKind))
        self._memory = self._choice(table, "memory", get_args(MemoryKind))
        self._connection = self._choice(table, "connection", get_args(ConnectionKind))
        self._ip = self._text(table, "ip")
        self._port = self._integer(table, "port")
        self._serial_port = self._text(table, "serial_port")
        serial_baud = self._integer(table, "serial_baud")
        self._serial_baud = 9600 if serial_baud is None else serial_baud
        capture_device = self._integer(table, "capture_device")
        self._capture_device = 0 if capture_device is None else capture_device
        self._check_required()

    @property
    def _where(self) -> str:
        """报错里写的这台机器的位置。"""
        return f"[switch.{self.switch}]"

    @property
    def _uses_botbase(self) -> bool:
        """取图、按键、内存里有没有用 botbase 的。一样都不用时不连 botbase。"""
        return "botbase" in (self._screen, self._controller, self._memory)

    def _check_required(self) -> None:
        """选了某种设备就必须写的项：WiFi 连 botbase 要 ip 和 port，单片机按键要 serial_port。"""
        if self._uses_botbase and self._connection == "wifi":
            if self._ip is None:
                raise SwitchesError(
                    f"{self._where} 用 WiFi 连 botbase，要写 ip，"
                    f"可以用 /usr/bin/python3 scripts/find_switch.py <mac> 找"
                )
            if self._port is None:
                raise SwitchesError(f"{self._where} 用 WiFi 连 botbase，要写 port，一般是 6000")
        if self._controller == "serial" and self._serial_port is None:
            raise SwitchesError(f"{self._where} 的 controller 是 serial，要写 serial_port")

    def _choice(self, table: Mapping[str, Any], key: str, options: tuple[Any, ...]) -> Any:
        """读一个有固定可选值的项，不分大小写，不写时是第一个。options 是那一项的类型列出的全部值。"""
        value = table.get(key, options[0])
        if not isinstance(value, str) or value.lower() not in options:
            raise SwitchesError(
                f"{self._where} 的 {key} 写的是 {value!r}，可以写 {'、'.join(options)}"
            )
        return value.lower()

    def _text(self, table: Mapping[str, Any], key: str) -> str | None:
        value = table.get(key)
        if value is None or value == "":
            return None
        if not isinstance(value, str):
            raise SwitchesError(f"{self._where} 的 {key} 要写成带引号的文字，现在是 {value!r}")
        return value

    def _integer(self, table: Mapping[str, Any], key: str) -> int | None:
        """读一个不小于 0 的整数，不写时是 None。"""
        value = table.get(key)
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise SwitchesError(f"{self._where} 的 {key} 要写不小于 0 的整数，现在是 {value!r}")
        return value

    # ---- 打开设备 ----

    def _open(
        self, opened: list[ImageSource | Controller | Memory]
    ) -> tuple[ImageSource, Controller, Memory | None]:
        """按配置打开设备，每打开一个就记进 opened，中途失败时调用方靠它关掉前面的。"""
        capture_card = serial_pad = botbase = None
        if self._screen == "capture":
            capture_card = CaptureCard.open(self._capture_device)
            opened.append(capture_card)
        if self._controller == "serial":
            # 串口路径在 _check_required 里已经查过有没有写
            assert self._serial_port is not None
            serial_pad = SerialPad.open(self._serial_port, self._serial_baud)
            opened.append(serial_pad)
        if self._uses_botbase:
            try:
                botbase = Botbase.open(self._connection, self._ip, self._port)
            except DeviceOpenError as error:
                used = [
                    label
                    for label, value in (
                        ("取图", self._screen),
                        ("按键", self._controller),
                        ("内存", self._memory),
                    )
                    if value == "botbase"
                ]
                raise DeviceOpenError(f"{'、'.join(used)}：{error}") from error
            opened.append(botbase)
        if botbase is None:
            # 不用 botbase：取图一定是采集卡、按键一定是单片机，内存一定是 none
            assert capture_card is not None and serial_pad is not None
            return capture_card, serial_pad, None
        return (
            capture_card or botbase,
            serial_pad or botbase,
            None if self._memory == "none" else botbase,
        )

    @staticmethod
    def _close_each(devices: Sequence[ImageSource | Controller | Memory | None]) -> None:
        """依次关掉 devices，同一个对象只关一次，None 跳过。"""
        closed: list[object] = []
        for device in devices:
            if device is None or any(device is done for done in closed):
                continue
            closed.append(device)
            device.close()

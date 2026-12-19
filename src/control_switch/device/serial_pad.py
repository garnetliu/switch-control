"""用单片机（伊机控固件）按键：电脑通过 TTL 串口发报文，单片机当成手柄插在 Switch 底座上。"""

import logging
import time
from typing import ClassVar, Protocol

import serial

from control_switch.types import Button, Side

from .base import Controller, check_button, check_side
from .errors import DeviceCheckError
from .switches import Machine


class SerialPort(Protocol):
    """用到的串口接口，serial.Serial 符合它。"""

    def write(self, data: bytes, /) -> int | None: ...

    def read(self, size: int, /) -> bytes: ...

    def reset_input_buffer(self) -> None: ...

    def close(self) -> None: ...


class SerialPad(Controller):
    """单片机按键，实现 Controller。"""

    # 按键名对应报文里按键字段的位
    BUTTON_BITS: ClassVar[dict[Button, int]] = {
        "Y": 0x01,
        "B": 0x02,
        "A": 0x04,
        "X": 0x08,
        "L": 0x10,
        "R": 0x20,
        "ZL": 0x40,
        "ZR": 0x80,
        "MINUS": 0x100,
        "PLUS": 0x200,
        "LSTICK": 0x400,
        "RSTICK": 0x800,
        "HOME": 0x1000,
        "CAPTURE": 0x2000,
    }
    # 十字键在报文里的值：上 0、右上 1、右 2、右下 3、下 4、左下 5、左 6、左上 7，居中 8
    HATS: ClassVar[dict[Button, int]] = {"DUP": 0, "DRIGHT": 2, "DDOWN": 4, "DLEFT": 6}
    # 报文里十字键居中、摇杆居中的值
    HAT_CENTER = 8
    AXIS_CENTER = 128

    def __init__(self, port: SerialPort) -> None:
        self._port = port
        self._last_sent: float | None = None
        self._closed = False
        # press、press_stick 按住的按键、十字键和摇杆，之后每个报文都带上
        self._held_buttons = 0
        # 十字键在报文里只有一个值，同时只能按住一个方向，再按别的方向就换成新的
        self._held_hat: int | None = None
        self._held_sticks: dict[Side, tuple[int, int]] = {}

    @staticmethod
    def _pack(raw: bytes) -> bytes:
        """按 7 位一组打包，最后一个字节最高位置 1（EasyCon SwitchReport.GetBytes）。"""
        n = 0
        bits = 0
        out: list[int] = []
        for b in raw:
            n = (n << 8) | b
            bits += 8
            while bits >= 7:
                bits -= 7
                out.append((n >> bits) & 0x7F)
                n &= (1 << bits) - 1
        out[-1] |= 0x80
        return bytes(out)

    @staticmethod
    def _describe(reply: bytes) -> str:
        """单片机的回应写成十六进制，没收到写「空」。"""
        return reply.hex().upper() if reply else "空"

    @classmethod
    def _command(cls, port: SerialPort, data: bytes, expected: int, step: str) -> None:
        """发一条命令，读 1 个字节，不是 expected 就关串口抛 DeviceCheckError。"""
        hint = "检查 TTL 的接线和波特率"
        try:
            port.write(data)
            reply = port.read(1)
        except OSError as error:
            port.close()
            raise DeviceCheckError(f"按键：单片机没有回应（{step}，{error}），{hint}") from error
        if reply != bytes([expected]):
            port.close()
            raise DeviceCheckError(
                f"按键：单片机没有回应（{step}，收到 {cls._describe(reply)}），{hint}"
            )

    @classmethod
    def connect(cls, port: SerialPort) -> "SerialPad":
        """在打开的串口上和单片机握手，停掉它里面存的脚本，返回 SerialPad；单片机没回应时关串口抛 DeviceCheckError。"""
        port.reset_input_buffer()
        cls._command(port, b"\xa5\xa5\x81", 0x80, "握手")
        cls._command(port, b"\xa5\x84", 0x83, "停脚本")
        return cls(port)

    def _packet(
        self,
        extra_buttons: int = 0,
        hat: int | None = None,
        extra_stick: tuple[Side, tuple[int, int]] | None = None,
    ) -> bytes:
        """按住的状态加上这一次的按键、十字键、摇杆，做成一个报文。hat 不传时用按住的十字键，没按住就居中。"""
        sticks = dict(self._held_sticks)
        if extra_stick is not None:
            sticks[extra_stick[0]] = extra_stick[1]
        center = (self.AXIS_CENTER, self.AXIS_CENTER)
        if hat is None:
            hat = self.HAT_CENTER if self._held_hat is None else self._held_hat
        buttons = self._held_buttons | extra_buttons
        raw = [
            buttons >> 8,
            buttons & 0xFF,
            hat,
            *sticks.get("LEFT", center),
            *sticks.get("RIGHT", center),
        ]
        return self._pack(bytes(raw))

    def _axis(self, value: int, *, up_is_positive: bool = False) -> int:
        """-STICK_MAX 到 STICK_MAX 换成 0 到 255，中心 128。"""
        if up_is_positive:
            value = -value
        return min(255, max(0, round(self.AXIS_CENTER + value * 127 / self.STICK_MAX)))

    def _stick_position(self, side: Side, x: int, y: int) -> tuple[int, int]:
        """摇杆坐标换成报文里的 (x, y)，side 不对抛 ValueError。"""
        check_side(side)
        return self._axis(x), self._axis(y, up_is_positive=True)

    def click(self, button: Button, delay: float = 0.15) -> None:
        """发按下的报文，等 0.1 秒，发松开的报文（回到按住的状态），再等 delay 秒。"""
        # 按下和松开两个报文之间隔多久
        press_time = 0.1
        check_button(button)
        if button in self.HATS:
            packet = self._packet(hat=self.HATS[button])
        else:
            packet = self._packet(extra_buttons=self.BUTTON_BITS[button])
        self._send(packet)
        time.sleep(press_time)
        self._send(self._packet())
        time.sleep(delay)

    def stick(self, side: Side, x: int, y: int, hold: float) -> None:
        """把摇杆推到 (x, y)，保持 hold 秒，再回中。y 正数向上。"""
        position = self._stick_position(side, x, y)
        self._send(self._packet(extra_stick=(side, position)))
        time.sleep(hold)
        self._send(self._packet())

    def press(self, button: Button) -> None:
        """按住按键，直到 release。十字键同时只能按住一个方向。"""
        check_button(button)
        if button in self.HATS:
            self._held_hat = self.HATS[button]
        else:
            self._held_buttons |= self.BUTTON_BITS[button]
        self._send(self._packet())

    def release(self, button: Button) -> None:
        """松开按键。"""
        check_button(button)
        if button in self.HATS:
            # 按住的是别的方向时不动它
            if self._held_hat == self.HATS[button]:
                self._held_hat = None
        else:
            self._held_buttons &= ~self.BUTTON_BITS[button]
        self._send(self._packet())

    def press_stick(self, side: Side, x: int, y: int) -> None:
        """把摇杆推到 (x, y) 并一直保持，直到 release_stick。y 正数向上。"""
        self._held_sticks[side] = self._stick_position(side, x, y)
        self._send(self._packet())

    def release_stick(self, side: Side) -> None:
        """摇杆回中。"""
        check_side(side)
        self._held_sticks.pop(side, None)
        self._send(self._packet())

    def close(self) -> None:
        """松开所有按住的，发一次中立报文（出错不管），再关串口，可以调多次。"""
        if self._closed:
            return
        self._closed = True
        self._held_buttons = 0
        self._held_hat = None
        self._held_sticks.clear()
        try:
            self._send(self._packet())
        except OSError:
            pass
        finally:
            self._port.close()

    def _send(self, packet: bytes) -> None:
        """补够和上一个报文的间隔，发出去，读回应。

        回 FE 抛 ConnectionError；回的不是 FF 就清掉串口里没读的，把同一个报文重发，重发完还不对抛 ConnectionError。
        报文是手柄的完整状态，重发同一个不会多按一次键。
        """
        # 两个报文之间至少隔多久（伊机控电脑端的最小间隔）
        min_gap = 0.03
        ok, busy = 0xFF, 0xFE
        # 回应不对时最多重发几次（真机 2026-11-30、2026-12-08 各偶发一次收到 01）
        resends = 2
        reply = b""
        for left in range(resends, -1, -1):
            if self._last_sent is not None:
                wait = min_gap - (time.monotonic() - self._last_sent)
                if wait > 0:
                    time.sleep(wait)
            self._port.write(packet)
            reply = self._port.read(1)
            self._last_sent = time.monotonic()
            if reply == bytes([ok]):
                return
            if reply == bytes([busy]):
                raise ConnectionError("单片机回 FE：它还在跑里面存的脚本，没有收按键")
            if left:
                logging.warning(f"单片机回应不对，收到 {self._describe(reply)}，重发这个报文")
                self._port.reset_input_buffer()
        raise ConnectionError(f"单片机回应不对，收到 {self._describe(reply)}")


def open_serial_pad(machine: Machine) -> SerialPad:
    """打开串口，握手，停掉单片机里存的脚本。用完要调 close（入口在退出时关）。"""
    # 串口路径读配置时 Machine 已经查过有没有写
    assert machine.serial_port is not None
    try:
        port = serial.Serial(machine.serial_port, machine.serial_baud, timeout=0.5)
    except (serial.SerialException, OSError) as error:
        raise DeviceCheckError(f"按键：串口 {machine.serial_port} 打不开：{error}") from error
    return SerialPad.connect(port)

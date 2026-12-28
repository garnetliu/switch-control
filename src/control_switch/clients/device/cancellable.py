"""取图、按键、读写内存外面包的一层：每次调用之前看一眼叫停的信号，已经叫停就抛 CancelledError，不再发命令。

检查在两条命令之间做，不会把一条命令打断在一半（USB 命令发到一半被打断，下次就连不上）。
close 和松开按键、摇杆（release、release_stick）不检查：叫停之后设备照样要关，
按住的键也要松开，不然机器上会一直按着（转圈的摇杆停了脚本人还在转）。
每次按键、推摇杆做完都用 logging.debug 记一行，用来算按键之后多久出画面。
"""

import logging
import threading

from control_switch.types import Button, Picture, Side

from ..errors import CancelledError
from .interfaces import Controller, ImageSource, Memory


def _check(cancelled: threading.Event) -> None:
    if cancelled.is_set():
        raise CancelledError


class CancellableImageSource(ImageSource):
    def __init__(self, source: ImageSource, cancelled: threading.Event) -> None:
        self._source = source
        self._cancelled = cancelled

    def grab(self) -> Picture:
        _check(self._cancelled)
        return self._source.grab()

    def close(self) -> None:
        self._source.close()


class CancellableController(Controller):
    def __init__(self, controller: Controller, cancelled: threading.Event) -> None:
        self._controller = controller
        self._cancelled = cancelled

    def click(self, button: Button, delay: float = 0.15) -> None:
        _check(self._cancelled)
        self._controller.click(button, delay)
        logging.debug(f"按完 {button}，之后等了 {delay} 秒")

    def stick(self, side: Side, x: int, y: int, hold: float) -> None:
        _check(self._cancelled)
        self._controller.stick(side, x, y, hold)
        logging.debug(f"推完摇杆 {side}（{x}，{y}），推了 {hold} 秒")

    def press(self, button: Button) -> None:
        _check(self._cancelled)
        self._controller.press(button)
        logging.debug(f"按住 {button}")

    def release(self, button: Button) -> None:
        self._controller.release(button)
        logging.debug(f"松开 {button}")

    def press_stick(self, side: Side, x: int, y: int) -> None:
        _check(self._cancelled)
        self._controller.press_stick(side, x, y)
        logging.debug(f"推住摇杆 {side}（{x}，{y}）")

    def release_stick(self, side: Side) -> None:
        self._controller.release_stick(side)
        logging.debug(f"松开摇杆 {side}")

    def close(self) -> None:
        self._controller.close()


class CancellableMemory(Memory):
    def __init__(self, memory: Memory, cancelled: threading.Event) -> None:
        self._memory = memory
        self._cancelled = cancelled

    def title_id(self) -> str:
        _check(self._cancelled)
        return self._memory.title_id()

    def peek(self, offset: int, size: int) -> bytes:
        _check(self._cancelled)
        return self._memory.peek(offset, size)

    def poke(self, offset: int, data: bytes) -> None:
        _check(self._cancelled)
        self._memory.poke(offset, data)

    def pointer_all(self, jumps: list[int]) -> int:
        _check(self._cancelled)
        return self._memory.pointer_all(jumps)

    def peek_absolute(self, address: int, size: int) -> bytes:
        _check(self._cancelled)
        return self._memory.peek_absolute(address, size)

    def poke_absolute(self, address: int, data: bytes) -> None:
        _check(self._cancelled)
        self._memory.poke_absolute(address, data)

    def close(self) -> None:
        self._memory.close()

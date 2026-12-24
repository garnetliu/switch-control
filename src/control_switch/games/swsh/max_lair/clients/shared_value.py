"""SharedValue：一份缓存，每台机器读到的各存一个。"""

import threading
import time
from typing import ClassVar

from control_switch.clients import CancelledError


class SharedValue[ValueT]:
    """一份缓存：机器名 → 这台机器读到的。存、清、等别的机器存好。

    等的时候被叫停抛 CancelledError，等太久抛 TimeoutError。
    """

    # 等的时候每隔多少秒看一次有没有被叫停
    _POLL_INTERVAL: ClassVar[float] = 0.2

    def __init__(self, description: str, cancelled: threading.Event):
        """description 是这份数据的说明，写在超时的报错里；cancelled 是叫停的信号。"""
        self._description = description
        self._cancelled = cancelled
        self._condition = threading.Condition()
        self._values: dict[str, ValueT] = {}

    def get(self, machine: str) -> ValueT | None:
        """machine 读到的，还没读到是 None。"""
        with self._condition:
            return self._values.get(machine)

    def put(self, machine: str, value: ValueT) -> None:
        """存 machine 读到的，叫醒在等的机器。"""
        with self._condition:
            self._values[machine] = value
            self._condition.notify_all()

    def clear(self, machine: str) -> None:
        """清掉 machine 读到的，没有就什么都不做。"""
        with self._condition:
            self._values.pop(machine, None)

    def wait(self, machine: str, timeout: float) -> ValueT:
        """等 machine 存好，返回它读到的。"""
        deadline = time.monotonic() + timeout
        with self._condition:
            # 等的时候放开锁
            while machine not in self._values:
                if self._cancelled.is_set():
                    raise CancelledError
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"等 {machine} 读{self._description}，等了 {timeout:g} 秒")
                self._condition.wait(self._POLL_INTERVAL)
            return self._values[machine]

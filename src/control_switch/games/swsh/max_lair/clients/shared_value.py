"""SharedValue：一份所有机器共用的数据。"""

import threading
import time
from collections.abc import Callable, Mapping
from typing import ClassVar

from control_switch.clients import CancelledError


class SharedValue[PartT, ResultT]:
    """一份所有机器共用的数据：存读到的、等别的机器、分发结果。PartT 是一台读到的数据，ResultT 是一台机器的结果。

    每一轮每台机器都要取一次结果：全部取走之后清空，下一轮接着用。
    等的时候被叫停抛 CancelledError，等太久抛 TimeoutError。
    """

    # 等的时候每隔多少秒看一次有没有被叫停
    _POLL_INTERVAL: ClassVar[float] = 0.2

    def __init__(self, description: str, machine_count: int, cancelled: threading.Event):
        """description 是这份数据的说明，写在超时的报错里；machine_count 是这次运行有几台机器，
        都取走结果才清空；cancelled 是叫停的信号。
        """
        self._description = description
        self._machine_count = machine_count
        self._cancelled = cancelled
        self._condition = threading.Condition()
        # 这一轮读到的：机器名 → 数据
        self._parts: dict[str, PartT] = {}
        # 这一轮算好的：机器名 → 结果，还没算是 None
        self._results: Mapping[str, ResultT] | None = None
        # 这一轮已经取走结果的机器
        self._taken: set[str] = set()

    def wait_new_round(self, machine: str, timeout: float) -> None:
        """machine 已经取走了这一轮的结果时，等别的机器也取走。"""
        with self._condition:
            self._wait(lambda: machine not in self._taken, timeout, "等别的机器取走上一轮的")

    def has_part(self, machine: str) -> bool:
        """这一轮 machine 是不是已经存过。"""
        with self._condition:
            return machine in self._parts

    def put(
        self,
        machine: str,
        part: PartT,
        needed: int,
        compute: Callable[[Mapping[str, PartT]], Mapping[str, ResultT]],
    ) -> None:
        """存 machine 读到的 part。存够 needed 台就用 compute 算出每台的结果，叫醒在等的机器。"""
        with self._condition:
            self._parts[machine] = part
            if len(self._parts) == needed:
                self._results = compute(self._parts)
                self._condition.notify_all()

    def take(self, machine: str, timeout: float) -> ResultT:
        """等这一轮的结果算出来，返回 machine 的那一项。"""
        self.wait_new_round(machine, timeout)
        with self._condition:
            self._wait(lambda: self._results is not None, timeout, "等别的机器读")
            assert self._results is not None
            result = self._results[machine]
            self._taken.add(machine)
            if len(self._taken) == self._machine_count:
                self._parts = {}
                self._results = None
                self._taken = set()
                self._condition.notify_all()
            return result

    def _wait(self, ready: Callable[[], bool], timeout: float, action: str) -> None:
        """拿着锁时调：等到 ready，等的时候放开锁。action 是在等什么，和这份数据的说明一起写在超时的报错里。"""
        deadline = time.monotonic() + timeout
        while not ready():
            if self._cancelled.is_set():
                raise CancelledError
            if time.monotonic() >= deadline:
                raise TimeoutError(f"{action}{self._description}，等了 {timeout:g} 秒")
            self._condition.wait(self._POLL_INTERVAL)

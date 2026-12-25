"""Reader：读一份数据，管由哪台机器读、读内存还是看画面。"""

from abc import ABC, abstractmethod
from typing import ClassVar

from control_switch.clients import Memory

from .run_file import MaxLairRunFile
from .switch import MaxLairSwitch


class Reader[ValueT](ABC):
    """读一份数据，ValueT 是它的类型。能读内存的读内存，不能的看画面。

    子类写 ONE_READER、怎么读内存（_read_memory）、怎么看画面（_read_screen）。
    """

    # 所有机器都一样、只要一台读的是 True；每台读自己的是 False
    ONE_READER: ClassVar[bool]

    def __init__(self, switch: MaxLairSwitch, run_file: MaxLairRunFile):
        self._switch = switch
        self._run_file = run_file
        # 读到的，还没读到是 None
        self._value: ValueT | None = None

    def read(self) -> ValueT | None:
        """读这份数据，读到过就不再读，直接返回。不由这台读、现在读不到返回 None。"""
        if self.ONE_READER and not self._is_reader():
            return None
        if self._value is None:
            memory = self._switch.memory
            self._value = self._read_screen() if memory is None else self._read_memory(memory)
        return self._value

    def _is_reader(self) -> bool:
        """只要一台读的数据，是不是由这台读：team 里第一台能读内存的，都不能就是房主。"""
        team, hacked = self._run_file.team, self._run_file.hacked
        return self._switch.name == next((name for name in team if name in hacked), team[0])

    @abstractmethod
    def _read_memory(self, memory: Memory) -> ValueT | None:
        """从内存读，现在读不到返回 None。"""

    @abstractmethod
    def _read_screen(self) -> ValueT | None:
        """看画面读，要按键的在这里按；现在读不到返回 None。"""

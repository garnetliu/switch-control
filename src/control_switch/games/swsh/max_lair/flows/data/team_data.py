"""TeamData：一份所有机器共用的数据。"""

from abc import abstractmethod
from collections.abc import Mapping
from typing import ClassVar

from control_switch.clients import Memory, Switch
from control_switch.flows import Flow

from ...clients import SharedValue
from ...session import MaxLairSession


class TeamData[PartT, ScreenT, ResultT](Flow[MaxLairSession, Switch, ResultT]):
    """一份所有机器共用的数据：要读的机器都读到了就算出每台的结果，每台取自己的。

    PartT 是一台读到的数据，ScreenT 是读画面时步骤传进来的画面，ResultT 是一台机器的结果。
    默认只有房主（team 的第一台）读，能读内存就读内存，不能就看画面；别的机器照样调，但不读，只等结果。
    子类写存在哪个字段（_shared）、怎么读内存（_read_memory）、怎么看画面（_read_screen）、怎么算（_compute），不只房主读的再写哪几台读（_readers）。
    只在一个地方读的，步骤里调 run()；要在几个地方读的，每个地方调一次 read()，最后调 result()。
    """

    # 等别的机器最多多少秒
    timeout: ClassVar[float] = 120.0

    def run(self) -> ResultT:
        """读一次，等到结果，返回这台的。"""
        self.read()
        return self.result()

    def read(self, screen: ScreenT | None = None) -> None:
        """读一次，screen 是现在的画面。这台不用读、这一轮已经读到过的，什么都不做。"""
        readers = self._readers()
        machine = self._switch.name
        if machine not in readers:
            return
        self._shared.wait_new_round(machine, self.timeout)
        if self._shared.has_part(machine):
            return
        memory = self._switch.memory
        part = self._read_screen(screen) if memory is None else self._read_memory(memory)
        if part is not None:
            self._shared.put(machine, part, len(readers), self._compute)

    def result(self) -> ResultT:
        """等到结果，返回这台的。每一轮每台都要调一次。"""
        return self._shared.take(self._switch.name, self.timeout)

    @property
    @abstractmethod
    def _shared(self) -> SharedValue[PartT, ResultT]:
        """这份数据存在 SharedData 的哪个字段。"""

    def _readers(self) -> tuple[str, ...]:
        """哪几台机器要读，默认只有房主。"""
        return self._sw.team[:1]

    @abstractmethod
    def _read_memory(self, memory: Memory) -> PartT | None:
        """从内存读，现在读不了返回 None。"""

    @abstractmethod
    def _read_screen(self, screen: ScreenT | None) -> PartT | None:
        """看画面读，要按键的在这里按；现在读不了返回 None。"""

    @abstractmethod
    def _compute(self, parts: Mapping[str, PartT]) -> Mapping[str, ResultT]:
        """用读到的数据（机器名 → 数据）算出每台机器的结果（机器名 → 结果），每台都要有。"""

"""Reader：读一份数据，管由哪台机器读、读内存还是看画面、读过没有。"""

from abc import ABC, abstractmethod
from typing import ClassVar

from control_switch.clients import Memory, Switch

from .shared_data import SharedData
from .shared_value import SharedValue


class Reader[ValueT](ABC):
    """读一份数据，ValueT 是它的类型。每台机器都调 read()，要不要读、怎么读由这里决定。

    子类写怎么读内存（_read_memory）、怎么看画面（_read_screen），要存的再写存在哪份缓存（_cache）。
    存了的一直留着，再读直接用；每一局要重新读的，在 MaxLairSession.clear_round 里清。
    """

    # 是不是只由一台机器读：True 是 team 里第一台能读内存的读，都不能就房主读，别的机器等它的结果；
    # False 是每台都读自己的
    ONE_READER: ClassVar[bool] = True
    # 等别的机器读，最多多少秒
    _WAIT_TIMEOUT: ClassVar[float] = 120.0

    def __init__(self, shared: SharedData, switch: Switch):
        self._shared = shared
        self._switch = switch

    def read(self) -> ValueT | None:
        """读这份数据，现在读不到返回 None，下次调再读。"""
        cache = self._cache
        if cache is None:
            return self._read()
        machine, reader = self._switch.name, self._reader()
        if machine != reader:
            return cache.wait(reader, self._WAIT_TIMEOUT)
        value = cache.get(machine)
        if value is None:
            value = self._read()
            if value is not None:
                cache.put(machine, value)
        return value

    def _read(self) -> ValueT | None:
        """能读内存的读内存，不能的看画面。"""
        memory = self._switch.memory
        return self._read_screen() if memory is None else self._read_memory(memory)

    def _reader(self) -> str:
        """由哪台机器读。"""
        if not self.ONE_READER:
            return self._switch.name
        team = self._shared.team
        return next((name for name in team if name in self._shared.hacked), team[0])

    @property
    def _cache(self) -> SharedValue[ValueT] | None:
        """这份数据存在 SharedData 的哪个字段，None 是不存，每次都读。只由一台机器读的必须存，别的机器从这里取。"""
        return None

    @abstractmethod
    def _read_memory(self, memory: Memory) -> ValueT | None:
        """从内存读，现在读不到返回 None。"""

    @abstractmethod
    def _read_screen(self) -> ValueT | None:
        """看画面读，要按键的在这里按；现在读不到返回 None。"""

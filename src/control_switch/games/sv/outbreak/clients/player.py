"""Player：人现在站的坐标。"""

import struct

from control_switch.clients import Memory

from .block import Position


class Player:
    """按指针链读人现在站的坐标：x、y、z 三个 float，实时的，不用存档。重启游戏后指针链照样能用（实测）。"""

    POSITION = struct.Struct("<3f")

    def __init__(self, memory: Memory, pointer: tuple[int, ...]) -> None:
        self._memory = memory
        self._pointer = pointer

    def position(self) -> Position:
        address = self._memory.pointer_all(list(self._pointer))
        x, y, z = self.POSITION.unpack(self._memory.peek_absolute(address, self.POSITION.size))
        return x, y, z

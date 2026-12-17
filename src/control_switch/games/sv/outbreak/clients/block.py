"""Block：存档里的一个块，和它的几种格式。"""

import struct
from abc import ABC, abstractmethod
from typing import ClassVar


class Block[T](ABC):
    """存档里的一个块：key 和数据的格式。

    每块数据前面有 HEADER_SIZE 个字节的头（类型，对象块还有长度，数组块还有个数和元素类型），写的时候照原样留着。
    DATA 是头后面数据的格式，都是小端。
    """

    HEADER_SIZE: ClassVar[int]
    DATA: ClassVar[struct.Struct]

    def __init__(self, key: int) -> None:
        self.key = key

    @property
    def size(self) -> int:
        """头加数据一共几个字节。"""
        return self.HEADER_SIZE + self.DATA.size

    @abstractmethod
    def decode(self, data: bytes) -> T:
        """头后面的数据（解密后）换成值。"""

    @abstractmethod
    def encode(self, value: T) -> bytes:
        """值换成头后面的数据（加密前）。"""


class BoolBlock(Block[bool]):
    """布尔：只有 1 字节类型，类型就是值，FALSE 是假，TRUE 是真。没有头。"""

    HEADER_SIZE = 0
    DATA = struct.Struct("<B")
    FALSE = 1
    TRUE = 2

    def decode(self, data: bytes) -> bool:
        return self.DATA.unpack(data)[0] == self.TRUE

    def encode(self, value: bool) -> bytes:
        return self.DATA.pack(self.TRUE if value else self.FALSE)


class ByteBlock(Block[int]):
    """1 字节的无符号数：1 字节类型 + 1 字节数据。"""

    HEADER_SIZE = 1
    DATA = struct.Struct("<B")

    def decode(self, data: bytes) -> int:
        return self.DATA.unpack(data)[0]

    def encode(self, value: int) -> bytes:
        return self.DATA.pack(value)


class UInt32Block(Block[int]):
    """4 字节的无符号数：1 字节类型 + 4 字节数据。"""

    HEADER_SIZE = 1
    DATA = struct.Struct("<I")

    def decode(self, data: bytes) -> int:
        return self.DATA.unpack(data)[0]

    def encode(self, value: int) -> bytes:
        return self.DATA.pack(value)


class PlayTimeBlock(Block[int]):
    """游戏时间，换成一共几秒：对象块，头是 1 字节类型、4 字节长度，数据是时、分、秒各 4 字节。

    格式照 PKHeX.Core 的 PlayTime9。
    """

    HEADER_SIZE = 5
    DATA = struct.Struct("<3i")

    def decode(self, data: bytes) -> int:
        hours, minutes, seconds = self.DATA.unpack(data)
        return hours * 3600 + minutes * 60 + seconds

    def encode(self, value: int) -> bytes:
        return self.DATA.pack(value // 3600, value // 60 % 60, value % 60)


# 地图上的坐标：x、y、z
Position = tuple[float, float, float]


class PositionBlock(Block[Position]):
    """坐标：数组块，头是 1 字节类型、4 字节个数、1 字节元素类型，数据是 3 个 float。"""

    HEADER_SIZE = 6
    DATA = struct.Struct("<3f")

    def decode(self, data: bytes) -> Position:
        x, y, z = self.DATA.unpack(data)
        return (x, y, z)

    def encode(self, value: Position) -> bytes:
        return self.DATA.pack(*value)


class OverworldSlot:
    """身边宝可梦那一块里的一格：开头是加密的 PK9（队伍格式），紧接着是它站的坐标，后面的字节不知道是什么，照原样留着。"""

    POKEMON_SIZE = 0x158
    POSITION = struct.Struct("<3f")

    def __init__(self, data: bytes) -> None:
        self.data = data

    @property
    def pokemon(self) -> bytes:
        return self.data[: self.POKEMON_SIZE]

    @property
    def position(self) -> Position:
        x, y, z = self.POSITION.unpack_from(self.data, self.POKEMON_SIZE)
        return (x, y, z)


class OverworldBlock(Block[tuple[OverworldSlot, ...]]):
    """身边已经生成的宝可梦：对象块，头是 1 字节类型、4 字节长度，数据是 SLOTS 格、每格 SLOT_SIZE 字节。

    格式照旧代码（读了真机上的数据），存档时才写进去。空的格子 PK9 的种类是 0。
    """

    SLOTS = 20
    SLOT_SIZE = 0x1D4
    HEADER_SIZE = 5
    DATA = struct.Struct(f"<{SLOTS * SLOT_SIZE}s")

    def decode(self, data: bytes) -> tuple[OverworldSlot, ...]:
        return tuple(
            OverworldSlot(data[index * self.SLOT_SIZE : (index + 1) * self.SLOT_SIZE])
            for index in range(self.SLOTS)
        )

    def encode(self, value: tuple[OverworldSlot, ...]) -> bytes:
        return b"".join(slot.data for slot in value)

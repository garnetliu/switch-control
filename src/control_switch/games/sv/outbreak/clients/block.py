"""Block：存档里的一个块，和它的几种格式。"""

import struct
from abc import ABC, abstractmethod
from typing import ClassVar, Generic, TypeVar

# 块里的数据读出来是什么
T = TypeVar("T")


class Block(ABC, Generic[T]):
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

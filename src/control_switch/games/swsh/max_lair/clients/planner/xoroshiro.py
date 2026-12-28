"""Xoroshiro：剑盾用的随机数生成器。"""

from typing import Self


class Xoroshiro:
    """Xoroshiro128+：同一个 seed 抽出来的数每次都一样。"""

    _MASK64 = (1 << 64) - 1

    def __init__(self, seed: int):
        self._s0 = seed & self._MASK64
        self._s1 = 0x82A2B175229D6A5B

    def copy(self) -> Self:
        """现在的状态复制一份，两份接着各抽各的。"""
        other = type(self)(0)
        other._s0, other._s1 = self._s0, self._s1
        return other

    def next_u32(self) -> int:
        """下一个随机数，32 位。"""
        s0, s1 = self._s0, self._s1
        result = (s0 + s1) & 0xFFFFFFFF
        s1 ^= s0
        self._s0 = ((s0 << 24 | s0 >> 40) ^ s1 ^ (s1 << 16)) & self._MASK64
        self._s1 = (s1 << 37 | s1 >> 27) & self._MASK64
        return result

    def draw(self, top: int) -> int:
        """抽一个 0 到 top 的数，抽到比 top 大的重抽。"""
        mask = (1 << top.bit_length()) - 1
        while True:
            value = self.next_u32() & mask
            if value <= top:
                return value

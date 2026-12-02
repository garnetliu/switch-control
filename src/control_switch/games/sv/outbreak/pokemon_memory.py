"""内存里队伍、盒子里的宝可梦，和人现在的坐标：改球、读坐标。"""

import struct

from control_switch.clients import Pkhex
from control_switch.device import Memory

from .balls import BALL_NAMES
from .scripts import CHANGE_BALL_SCRIPT
from .types import BallChange

# 队伍、盒子里一只宝可梦的数据有多长（加密的 PK9 加上能力值）
POKEMON_SIZE = 0x158
# 一个盒子有几格
BOX_SLOTS = 30
# 一次最多往内存里写多少字节：USB 上一次写 0x898 字节出过错，1 KB 以内没问题
_POKE_SIZE = 0x100


def read_position(memory: Memory, pointer: tuple[int, ...]) -> tuple[float, float, float]:
    """按 pointer 这条指针链读人现在的坐标 x、y、z。只能在野外读：别的画面这条链可能指到读不了的地址。"""
    address = memory.pointer_all(list(pointer))
    x, y, z = struct.unpack("<3f", memory.peek_absolute(address, 12))
    return x, y, z


def change_ball(
    memory: Memory, pkhex: Pkhex, pointer: tuple[int, ...], count: int, ec: int, ball: str
) -> BallChange | None:
    """pointer 这条指针链指着连着放的 count 只宝可梦（队伍里的一格，或者一个盒子的 30 格），
    在里面找加密常数是 ec 的那只，把球改成 ball（简体中文名）。ball 是空字符串就只找、不改。

    返回找到的那一只；没有这只返回 None；球名不在 BALL_NAMES 里（先于一切）抛 ValueError。
    """
    if ball and ball not in BALL_NAMES:
        raise ValueError(f"没有叫「{ball}」的球")
    start = memory.pointer_all(list(pointer))
    raw = memory.peek_absolute(start, count * POKEMON_SIZE)
    result = pkhex.execute(
        CHANGE_BALL_SCRIPT,
        {"data": raw.hex(), "size": POKEMON_SIZE, "ec": ec, "ball": ball},
    )
    if result is None:
        return None
    found = BallChange(result["index"], result["name"], result["ball"])
    if not ball:
        return found
    if not result["data"]:
        raise RuntimeError(f"PKHeX 认不出「{ball}」这个球的名字")
    changed = bytes.fromhex(result["data"])
    address = start + found.index * POKEMON_SIZE
    for offset in range(0, len(changed), _POKE_SIZE):
        memory.poke_absolute(address + offset, changed[offset : offset + _POKE_SIZE])
    if memory.peek_absolute(address, POKEMON_SIZE) != changed:
        raise RuntimeError("改球之后读回来和写进去的不一样")
    return found

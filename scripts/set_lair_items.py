"""把极巨大冒险要用的极矿石和究极球的数量直接写进游戏内存，各写成 999。

只写内存，不存档——写完自己在游戏里操作保存。先让游戏停在能读写内存的状态
（botbase 连得上、挂着调试器）。

用法：uv run python scripts/set_lair_items.py [机器]   机器默认 living
"""

import sys

from control_switch.clients import Log
from control_switch.device import close_devices, create_devices
from control_switch.device.base import Memory
from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.session import Session

TARGET = 999  # 数量上限是 10 位，1023，999 放得下

# 道具在道具块里每格 4 字节小端：低 11 位是道具编号，第 15 位起 10 位是数量（见 Addresses.items）
ITEM_MASK = 0x7FF
COUNT_SHIFT = 15
COUNT_MASK = 0x3FF


def _set_count(memory: Memory, offset: int, slots: int, item: int, target: int) -> int:
    """把道具块 offset 处那个口袋里编号为 item 的道具数量写成 target，返回原来的数量。

    口袋里已经有就只改数量、留着其它位（编号、是否新获得等）；没有就写进第一个空格。
    口袋满了（没有空格）抛 RuntimeError。
    """
    data = memory.peek(offset, slots * 4)
    empty = None
    for start in range(0, len(data), 4):
        value = int.from_bytes(data[start : start + 4], "little")
        if value & ITEM_MASK == item:
            new = (value & ~(COUNT_MASK << COUNT_SHIFT)) | ((target & COUNT_MASK) << COUNT_SHIFT)
            if new != value:
                memory.poke(offset + start, new.to_bytes(4, "little"))
            return (value >> COUNT_SHIFT) & COUNT_MASK
        if empty is None and value & ITEM_MASK == 0:
            empty = start
    if empty is None:
        raise RuntimeError(f"口袋满了，放不下编号 {item} 的道具")
    new = (item & ITEM_MASK) | ((target & COUNT_MASK) << COUNT_SHIFT)
    memory.poke(offset + empty, new.to_bytes(4, "little"))
    return 0


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    switch = args[0] if args else "living"
    config = GameConfig()
    a = config.addresses
    items: dict[str, tuple[int, int, int]] = {
        "极矿石": (a.item_pouch_offset, a.item_pouch_slots, config.dynite_ore_item),
        "究极球": (a.ball_pouch_offset, a.ball_pouch_slots, config.ball_items["究极球"]),
    }
    devices = create_devices(switch, frozenset({"memory"}))
    # 只改道具数量，不开日志文件，结果用 print 输出
    sw = Session(config, switch, devices, Log(config.log_dir, switch))
    try:
        for name, (pouch_offset, slots, item) in items.items():
            old = _set_count(sw.memory, a.items + pouch_offset, slots, item, TARGET)
            print(f"{name} {old} → {TARGET}")
    finally:
        close_devices(devices)


if __name__ == "__main__":
    main()

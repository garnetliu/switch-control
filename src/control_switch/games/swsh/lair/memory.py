"""读内存的做法：步骤要的游戏数据，在能读内存（sw.has_memory）的机器上从内存里拿。

步骤不直接调这里的函数，调 readers.py，由它决定破解和没破解怎么拿。
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import replace

from . import readers
from .session import LairSession


def other_version(sw: LairSession) -> tuple[str, ...]:
    """读 Title ID，返回这个版本遇不到的神兽。不是剑或盾抛 RuntimeError。"""
    title_id = sw.memory.title_id().strip().upper()
    if title_id not in sw.config.lair_version_exclusives:
        raise RuntimeError(f"不是剑或盾，Title ID 是 {title_id!r}")
    return sw.config.lair_version_exclusives[title_id]


def ore_count(sw: LairSession) -> int:
    """从内存读极矿石的数量。"""
    addresses = sw.config.addresses
    return _item_count(
        sw, addresses.item_pouch_offset, addresses.item_pouch_slots, sw.config.dynite_ore_item
    )


def ball_counts(sw: LairSession) -> dict[str, int]:
    """从内存读配置里用来抓宝可梦的球的数量：普通的和抓首领的，一样就只有一项。

    不知道道具编号的球不在结果里。
    """
    addresses = sw.config.addresses
    counts: dict[str, int] = {}
    for ball in (sw.config.base_ball, sw.config.legendary_ball):
        if ball in sw.config.ball_items:
            counts[ball] = _item_count(
                sw,
                addresses.ball_pouch_offset,
                addresses.ball_pouch_slots,
                sw.config.ball_items[ball],
            )
    return counts


def caught_legends(sw: LairSession) -> tuple[tuple[str, ...], bool]:
    """从存档数据读 (已经抓到的神兽, 究极异兽解锁了没有)，神兽按 lair_caught_keys 的顺序。

    内存里有一张存档数据块的表，按编号从小到大排，每项 0x20 字节：开头 4 字节是编号，
    第 8 字节起 8 字节是数据的绝对地址。开关型的数据只有 1 字节，和存档文件里一样是打乱过的
    （_scramble），还原后 1 是否、2 是是。表里找不到编号或者值不是 1、2 抛 RuntimeError。
    """
    addresses = sw.config.addresses
    start, end = addresses.caught_table
    table = sw.memory.peek(start, end - start)
    pointers = {
        int.from_bytes(table[offset : offset + 4], "little"): int.from_bytes(
            table[offset + 8 : offset + 16], "little"
        )
        for offset in range(0, len(table), 0x20)
    }
    keys = sw.config.lair_caught_keys
    missing = [name for name, key in keys.items() if key not in pointers]
    if missing:
        raise RuntimeError(f"存档数据块的表里找不到这些神兽的编号：{missing}")
    low = min(pointers[key] for key in keys.values())
    high = max(pointers[key] for key in keys.values())
    values = sw.memory.peek_absolute(low, high - low + 1)
    caught = tuple(
        name for name, key in keys.items() if _flag(key, values[pointers[key] - low], name)
    )

    key = sw.config.lair_ultra_beasts_key
    entry = sw.memory.peek(addresses.ultra_beasts_entry, 0x10)
    if int.from_bytes(entry[:4], "little") != key:
        raise RuntimeError("存档数据块的表里「究极异兽解锁了没有」那一项的编号不对")
    value = sw.memory.peek_absolute(int.from_bytes(entry[8:16], "little"), 1)[0]
    return caught, _flag(key, value, "究极异兽解锁了没有")


def read_lair_notes(sw: LairSession) -> list[int]:
    """读四个 Lair note 的种类编号。"""
    return [
        int.from_bytes(sw.memory.peek(address, 2), "little")
        for address in sw.config.addresses.lair_notes
    ]


def read_seed(sw: LairSession) -> int:
    """读这一局的冒险 seed。"""
    raw = sw.memory.peek(sw.config.addresses.seed, 8)
    if len(raw) != 8:
        raise RuntimeError(f"路线 seed 读取长度错误：{len(raw)}")
    seed = int.from_bytes(raw, "little")
    logging.info(f"读取到的 seed 是 {seed}")
    return seed


def read_rentals(sw: LairSession) -> list[str]:
    """读选宝可梦界面上三只租借宝可梦的 name_id，顺序和界面一样。"""
    records = sw.pk8.read(sw.config.addresses.starter_candidates)
    return [sw.data.name_id(record.species, record.form) for record in records]


def read_team(sw: LairSession) -> readers.TeamStatus:
    """重新读队伍内存，算出每只的血量比例，和自己 4 个招式的剩余 PP。

    当前血量用内存里的值。内存记录里的最大血量不对，改用内存里的等级、个体值、努力值算；
    数据文件里的个体值是统一写的 15，和游戏里的不一样，不能直接用。
    """
    records = sw.pk8.read(sw.config.addresses.party)
    team = []
    hps = []
    for record in records:
        name = sw.data.name_id(record.species, record.form)
        pokemon = replace(
            sw.data.pokemon_object(name),
            level=record.level,
            ivs=record.ivs,
            evs=record.evs,
        )
        max_hp = pokemon.stats[0]
        team.append((name, record.hp / max_hp if max_hp else 1.0))
        hps.append(f"{pokemon.name(sw.config.language)} {record.hp}/{max_hp}")
    logging.info(f"队伍血量: {'，'.join(hps)}")
    # 每只带着什么道具：遇到背包客之后能看出四个人各拿了哪一样
    items = [record.item_name if record.item else "无" for record in records]
    logging.info(f"队伍道具: {'，'.join(items)}")
    abilities = [f"{record.ability_name}（{record.ability_number}）" for record in records]
    logging.info(f"队伍特性: {'，'.join(abilities)}")
    return readers.TeamStatus(team=team, own_pp=list(records[0].pp))


def read_opponent(sw: LairSession) -> str:
    """返回对手的 name_id。第 4 场是首领，直接用这一局的首领；其他场从对手内存记录识别。

    对手（首领也是）的内存记录都读一次记进日志，复盘和核对伤害用。
    """
    record = sw.pk8.read([sw.config.addresses.opponent])[0]
    boss = sw.game.num_caught == 3
    # 首领不一定在租借宝可梦的表里，名字直接用这一局的首领，另外记下内存里的种类编号
    name = sw.game.boss if boss else sw.data.name_id(record.species, record.form)
    # 对手的特性、性格、性别、个体值：看它们是不是 seed 定死的（同一张图每局一样）
    logging.info(
        f"对手 {name}（种类 {record.species}）：特性 {record.ability_name}（编号 {record.ability_number}），"
        f"性格 {record.nature_id}，性别 {record.gender}，个体值 {list(record.ivs)}，"
        f"等级 {record.level}，记录里的血量 {record.hp}/{record.max_hp}，"
        f"招式 {list(record.moves)}，道具 {record.item_name or '无'}"
    )
    return name


def log_battle_data(sw: LairSession, names: Sequence[str]) -> None:
    """把这回合选招时对手和我方四只战斗里的实时数据记进日志，之后可以逐回合复盘。

    names 依次是对手、自己、队友 1～3 的 name_id。
    每只的 PK8 记录往前 battle_data 字节起是它战斗用的数据（见 docs/实测-对手的真实血量.md）：
    种类、最大血量、当前血量各 2 字节（最大血量是极巨化之后的）；0x232 起是攻击、防御、特攻、特防、速度；
    0x244 起 7 字节是能力变化的等级（攻击、防御、特攻、特防、速度、命中、闪避，6 是没变）；
    0x258 起是 4 个招式，每个 28 字节，开头 2 字节是招式编号，第 4、5 字节是剩余 PP 和 PP 上限。
    特性、个体值、性格、道具每场开打时记过（「队伍特性」「队伍道具」「对手」那几行）。
    """
    addresses = sw.config.addresses
    data_size = 0x2C8
    labels = ["对手", "自己", "队友1", "队友2", "队友3"]
    for label, name, address in zip(
        labels, names, (addresses.opponent, *addresses.party), strict=True
    ):
        data = sw.memory.peek(address - addresses.battle_data, data_size)
        numbers = [int.from_bytes(data[at : at + 2], "little") for at in range(0, 6, 2)]
        stats = [int.from_bytes(data[at : at + 2], "little") for at in range(0x232, 0x23C, 2)]
        stages = [value - 6 for value in data[0x244:0x24B]]
        known = {move.id_num: move.name() for move in sw.data.pokemon_object(name).moves}
        moves = []
        for at in range(0x258, data_size, 28):
            number = int.from_bytes(data[at : at + 2], "little")
            if number:
                moves.append(f"{known.get(number, number)} {data[at + 4]}/{data[at + 5]}")
        logging.info(
            f"回合数据 {label} {name}（种类 {numbers[0]}）：血量 {numbers[2]}/{numbers[1]}，"
            f"能力 {stats}，变化 {stages}，招式 {'、'.join(moves)}"
        )


def _flag(key: int, value: int, what: str) -> bool:
    """还原一个开关型数据块的值。key 是它的编号，value 是内存里那 1 字节。"""
    plain = value ^ _scramble(key)
    if plain not in (1, 2):
        raise RuntimeError(f"「{what}」读出来的值是 {plain}，应该是 1 或 2")
    return plain == 2


def _item_count(sw: LairSession, offset: int, slots: int, item: int) -> int:
    """从内存读背包一个口袋里某个道具的数量，口袋里没有返回 0。

    offset 是这个口袋在道具块里的位置，slots 是它有几格，item 是道具编号。
    """
    data = sw.memory.peek(sw.config.addresses.items + offset, slots * 4)
    for start in range(0, len(data), 4):
        value = int.from_bytes(data[start : start + 4], "little")
        if value & 0x7FF == item:
            return (value >> 15) & 0x3FF
    return 0


def _scramble(key: int) -> int:
    """存档数据块打乱用的第一个字节（PKHeX 的 SCXorShift32）：编号里有几个 1 就把它变换几次，取最低 8 位。"""
    for _ in range(key.bit_count()):
        key ^= (key << 2) & 0xFFFFFFFF
        key ^= key >> 15
        key ^= (key << 13) & 0xFFFFFFFF
    return key & 0xFF

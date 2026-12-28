"""SaveFlags：剑盾存档里的开关。"""

import logging
from collections.abc import Mapping
from typing import ClassVar

from control_switch.clients import Memory

from ...types import Game
from ..pokemon_data import PokemonData


class SaveFlags:
    """一台机器的剑盾（1.3.2）存档里的开关，从内存读：抓过哪些首领、究极异兽解锁了没有。"""

    # 存档数据的表里放首领「抓过没有」的那一段，和「究极异兽解锁了没有」那一项。
    # 每项 0x20 字节：开头 4 字节是编号，第 8 字节起 8 字节是数据的绝对地址
    _CAUGHT_TABLE = (0x4504C848, 0x4504CEA8)
    _ENTRY_SIZE = 0x20
    _ULTRA_BEASTS_ENTRY = 0x45042208
    _ULTRA_BEASTS_KEY = 0xB99A1E28
    # 首领的 name_id → 「抓过没有」的编号（PKHeX 的 SaveBlockAccessor8SWSH.KCaptured…）
    _CAUGHT_KEYS: ClassVar[Mapping[str, int]] = {
        "articuno": 0xF75E52CF,
        "zapdos": 0xF75E5635,
        "moltres": 0xF75E511C,
        "mewtwo": 0xF75E4DB6,
        "raikou": 0xF75E4C03,
        "entei": 0xF75E4A50,
        "suicune": 0xF75E4F69,
        "lugia": 0xF75E621A,
        "ho-oh": 0xF75E63CD,
        "latias": 0xF760948B,
        "latios": 0xF76092D8,
        "kyogre": 0xF760963E,
        "groudon": 0xF76097F1,
        "rayquaza": 0xF7609B57,
        "uxie": 0xF76099A4,
        "mesprit": 0xF7609D0A,
        "azelf": 0xF7609EBD,
        "dialga": 0xF76086F3,
        "palkia": 0xF7608540,
        "heatran": 0xF7582323,
        "giratina-altered": 0xF7582170,
        "cresselia": 0xF75824D6,
        "tornadus-incarnate": 0xF7582689,
        "thundurus-incarnate": 0xF758283C,
        "reshiram": 0xF7582BA2,
        "zekrom": 0xF7582D55,
        "landorus-incarnate": 0xF75829EF,
        "kyurem": 0xF7582F08,
        "xerneas": 0xF75830BB,
        "yveltal": 0xF75B3AF9,
        "zygarde-50": 0xF75B3946,
        "tapu-koko": 0xF75B3793,
        "tapu-lele": 0xF75B35E0,
        "tapu-bulu": 0xF75B41C5,
        "tapu-fini": 0xF75B4012,
        "solgaleo": 0xF75B3E5F,
        "lunala": 0xF75B3CAC,
        "nihilego": 0xF75B46DE,
        "buzzwole": 0xF769AAC6,
        "pheromosa": 0xF769AC79,
        "xurkitree": 0xF769A760,
        "celesteela": 0xF769B192,
        "kartana": 0xF769A913,
        "guzzlord": 0xF769B345,
        "necrozma": 0xF75B4891,
        "stakataka": 0xF769B85E,
        "blacephalon": 0xF769AFDF,
    }

    # 剑、盾各自没有的首领
    _MISSING: ClassVar[Mapping[Game, frozenset[str]]] = {
        Game.SWORD: frozenset(
            ("lugia", "latias", "kyogre", "palkia", "thundurus-incarnate", "zekrom", "yveltal", "lunala")
        ),
        Game.SHIELD: frozenset(
            ("ho-oh", "latios", "groudon", "dialga", "tornadus-incarnate", "reshiram", "xerneas", "solgaleo")
        ),
    }  # fmt: skip
    # 究极异兽，和跟着一起解锁的奈克洛兹玛
    _ULTRA_BEASTS = frozenset(
        ("necrozma", "nihilego", "buzzwole", "pheromosa", "xurkitree", "kartana", "celesteela", "guzzlord",
         "blacephalon", "stakataka")
    )  # fmt: skip

    def __init__(self, memory: Memory):
        self._memory = memory

    def legends(self, game: Game, data: PokemonData) -> tuple[str, ...]:
        """这个存档还能遇到的首领，name_id，按遭遇表的顺序：去掉这个版本没有的、抓过的、没解锁的究极异兽。"""
        caught = self._caught_bosses()
        gone = caught | self._MISSING[game]
        if not self._ultra_beasts_unlocked():
            gone |= self._ULTRA_BEASTS
        bosses = [data.boss_by_species[row.species] for row in data.rows if row.is_boss]
        names = "、".join(data.pokemon(name).name for name in bosses if name in caught)
        legends = tuple(name for name in bosses if name not in gone)
        logging.info(f"抓过的首领：{names or '没有'}；还能遇到 {len(legends)} 只")
        return legends

    def _caught_bosses(self) -> set[str]:
        """抓过（带走）的首领的 name_id。"""
        start, end = self._CAUGHT_TABLE
        table = self._memory.peek(start, end - start)
        addresses = dict(
            self._entry(table[offset : offset + self._ENTRY_SIZE])
            for offset in range(0, len(table), self._ENTRY_SIZE)
        )
        missing = [name for name, key in self._CAUGHT_KEYS.items() if key not in addresses]
        if missing:
            raise RuntimeError(f"存档数据的表里找不到这些首领：{missing}")
        # 这些数据离得近，一次读完
        wanted = {name: addresses[key] for name, key in self._CAUGHT_KEYS.items()}
        low = min(wanted.values())
        values = self._memory.peek_absolute(low, max(wanted.values()) - low + 1)
        return {
            name
            for name, address in wanted.items()
            if self._flag(self._CAUGHT_KEYS[name], values[address - low])
        }

    def _ultra_beasts_unlocked(self) -> bool:
        """极巨大冒险里能不能遇到究极异兽。"""
        key, address = self._entry(self._memory.peek(self._ULTRA_BEASTS_ENTRY, self._ENTRY_SIZE))
        if key != self._ULTRA_BEASTS_KEY:
            raise RuntimeError("存档数据的表里「究极异兽解锁了没有」那一项的编号不对")
        return self._flag(key, self._memory.peek_absolute(address, 1)[0])

    @staticmethod
    def _entry(entry: bytes) -> tuple[int, int]:
        """存档数据的表里的一项：编号、数据的绝对地址。"""
        return int.from_bytes(entry[:4], "little"), int.from_bytes(entry[8:16], "little")

    @staticmethod
    def _flag(key: int, value: int) -> bool:
        """还原一个开关：key 是编号，value 是内存里的那 1 字节，用编号打乱过（PKHeX 的 SCXorShift32）。"""
        mask = key
        for _ in range(key.bit_count()):
            mask ^= mask << 2 & 0xFFFFFFFF
            mask ^= mask >> 15
            mask ^= mask << 13 & 0xFFFFFFFF
        plain = value ^ mask & 0xFF
        if plain not in (1, 2):
            raise RuntimeError(f"编号 {key:#x} 的开关读出来是 {plain}，应该是 1 或 2")
        return plain == 2

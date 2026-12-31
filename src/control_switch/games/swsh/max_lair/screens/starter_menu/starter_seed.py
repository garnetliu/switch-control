"""StarterSeed：在选初始宝可梦的画面上读 seed，算好这一局。"""

import logging

from control_switch.clients import Memory

from ...clients import (
    MaxLairRunFile,
    MaxLairSwitch,
    Planner,
    PokemonData,
    Reader,
)
from ...types import Plan
from .starter import Starter


class StarterSeed(Reader[Plan], Starter):
    """选初始宝可梦的画面，read() 是这一局打的首领、路线图、首发的分。

    能读内存的按 seed 算。读不到 seed 的，首领是房主选的，没有路线图和分；上一局用了 keep path 的，不读不算，都是原来的。
    seed 组队时开始之后才读得到，进了岔路口又读不到了。
    """

    ONE_READER = True

    # 剑盾 1.3.2 里 seed 的内存地址（docs/实测-大冒险seed.md）。一个人打的在 heap 上；
    # 组队的是房主的 seed，房主和队友都按这条指针链读，一个人打时这里是 0
    _ALONE = 0x4514A4B0
    _TEAM = (0x26365B8, 0x68, 0x78, 0x60, 0x10C0, 0x760)
    _SIZE = 8
    # 组队时这一局的首领的全国图鉴编号，和 seed 在同一个对象里，一起出现
    _TEAM_BOSS = (*_TEAM[:-1], 0x72C)
    _BOSS_SIZE = 4

    def __init__(self, switch: MaxLairSwitch, run_file: MaxLairRunFile, data: PokemonData):
        super().__init__(switch, run_file)
        self._data = data

    def _read_memory(self, memory: Memory) -> Plan:
        """读 seed 算；上一局用了 keep path、读不到 seed 的不算。"""
        seed = None if self._run_file.route is not None else self._seed(memory)
        if seed is None:
            return self._read_screen()
        players = self._run_file.round.player_count
        boss = self._boss(memory)
        return Planner(self._data).plan(
            seed, boss, self._run_file.PLAYERS, players, memory, self._switch.game
        )

    def _read_screen(self) -> Plan:
        """画面上没有 seed，不算：上一局用了 keep path 的都是原来的，没有路线图的只知道房主选的首领。"""
        run_file = self._run_file
        boss = run_file.chosen_boss if run_file.route is None else run_file.round_boss
        return Plan(boss, run_file.route, run_file.starters, run_file.starter_team, run_file.swaps)

    def _seed(self, memory: Memory) -> int | None:
        """这一局的 seed，读不到是 None。"""
        if self._run_file.round.player_count == 1:
            value = memory.peek(self._ALONE, self._SIZE)
        else:
            value = memory.peek_absolute(memory.pointer_all(list(self._TEAM)), self._SIZE)
        seed = int.from_bytes(value, "little")
        logging.info(f"这一局的 seed 是 {seed}")
        if not seed:
            logging.warning("没有读到 seed，这一局不按 seed 算")
            return None
        return seed

    def _boss(self, memory: Memory) -> str | None:
        """这一局的首领的 name_id：房主选了的就是它，组队选「不指定」的从内存读。一个人打选「不指定」的、读不到的是 None。"""
        run_file = self._run_file
        if run_file.chosen_boss or run_file.round.player_count == 1:
            return self._data.find_boss(run_file.chosen_boss)
        address = memory.pointer_all(list(self._TEAM_BOSS))
        species = int.from_bytes(memory.peek_absolute(address, self._BOSS_SIZE), "little")
        name_id = self._data.boss_by_species.get(species)
        if name_id is None:
            logging.warning(f"没有读到首领，读到的编号是 {species}")
            return None
        logging.info(f"读到这一局的首领是{self._data.pokemon(name_id).name}")
        return name_id

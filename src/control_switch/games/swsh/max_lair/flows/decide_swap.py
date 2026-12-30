"""DecideSwap：能换宝可梦时，算这台机器换不换。"""

import logging

from control_switch.clients import Memory
from control_switch.flows import Flow

from ..clients import MaxLairSwitch, Planner, Reader
from ..session import MaxLairSession
from ..types import Swap, SwapEvent


class DecideSwap(Reader[int], Flow[MaxLairSession, MaxLairSwitch, bool]):
    """抓到一只之后、遇到研究员时，返回这台机器换不换。

    每台机器都要跑：由一台机器定谁换，把谁换、换完的队伍写进共用的数据，都等它写完，再看是不是自己。
    swaps 里记了谁换的直接用，没记的按现在的队伍算。
    队伍不能等下一场开头再改：抓完一只，下一场之前还可能遇到研究员，要按换完的队伍算。
    read() 是由队伍里第几个位置换，从 1 开始，没有人换是 0。
    """

    ONE_READER = True

    def __init__(self, sw: MaxLairSession, switch: MaxLairSwitch, event: SwapEvent, place: str):
        """event 是抓到一只还是遇到研究员；place 是在哪里，写法和 PokemonData.events 的位置一样。"""
        Flow.__init__(self, sw, switch)
        Reader.__init__(self, switch, sw.run_file)
        self._place = place
        # swaps 里没有记的时候用：抓到的就是这一场的对手，研究员给的不知道是哪只
        pokemon = sw.run_file.opponent if event == "catch" else ""
        self._swap = sw.run_file.find_swap(event, place) or Swap(event, place, pokemon)

    def run(self) -> bool:
        run_file = self._sw.run_file
        run_file.save_swap_taker(self._switch.name, self.read())
        run_file.all_ready.wait()
        return run_file.swap_taker == run_file.position(self._switch.name)

    def _read_memory(self, memory: Memory) -> int:
        """要的都在共用的数据里，能不能读内存都一样。"""
        return self._read_screen()

    def _read_screen(self) -> int:
        swap = self._swap
        taker = self._compute() if swap.taker is None else swap.taker
        source = "算出来" if swap.taker is None else "记的是"
        if not taker:
            logging.info(f"{self._place} {source}没有人换")
            return taker
        pokemon = swap.pokemon_for(taker)
        logging.info(
            f"{self._place} {source}第 {taker} 个位置换上{pokemon or '一只，不知道是哪只'}"
        )
        # 不知道研究员给哪只的，读到他说的话再写
        if pokemon:
            self._sw.run_file.replace_member(self._switch.name, taker, pokemon)
        return taker

    def _compute(self) -> int:
        """按现在的队伍算谁换。"""
        run_file, data = self._sw.run_file, self._sw.pokemon
        return Planner(data).swap_taker(
            data.find_boss(run_file.round_boss),
            run_file.round.team,
            run_file.PLAYERS,
            len(run_file.team),
            run_file.lives_left,
            self._swap,
        )

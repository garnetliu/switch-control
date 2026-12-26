"""DecideSwap：能换宝可梦时，算这台机器换不换。"""

import logging

from control_switch.clients import Memory
from control_switch.flows import Flow

from ..clients import MaxLairSwitch, Planner, Reader
from ..session import MaxLairSession
from ..types import Swap, SwapEvent


class DecideSwap(Reader[int], Flow[MaxLairSession, MaxLairSwitch, bool]):
    """抓到一只之后、遇到研究员时，返回这台机器换不换。

    每台机器都要跑：由一台机器按现在的队伍算谁换，写进共用的数据，都等它写完，再看是不是自己。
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
        self._default = Swap(event, place, pokemon)

    def run(self) -> bool:
        run_file = self._sw.run_file
        run_file.save_swap_taker(self._switch.name, self.read())
        run_file.all_ready.wait()
        return run_file.swap_taker == run_file.position(self._switch.name)

    def _read_memory(self, memory: Memory) -> int:
        """算的时候要的都在共用的数据里，能不能读内存都一样算。"""
        return self._read_screen()

    def _read_screen(self) -> int:
        run_file, data = self._sw.run_file, self._sw.pokemon
        assert run_file.round is not None
        swap = self._find_swap()
        machines = len(run_file.team)
        taker = Planner(data).swap_taker(
            data.find_boss(run_file.round_boss),
            run_file.round.team,
            machines,
            run_file.lives_left,
            swap,
        )
        self._log(swap, taker, machines)
        return taker

    def _find_swap(self) -> Swap:
        """这一次能换上哪只，先查 swaps 里记的。"""
        default = self._default
        return next(
            (
                swap
                for swap in self._sw.run_file.swaps
                if (swap.event, swap.place) == (default.event, default.place)
            ),
            default,
        )

    def _log(self, swap: Swap, taker: int, machines: int) -> None:
        """谁换、换上哪只写进日志。"""
        if not taker:
            logging.info(f"{self._place} 算出来没有人换")
            return
        teammate = swap.if_skipped
        pokemon = swap.pokemon if taker <= machines or teammate is None else teammate.pokemon
        logging.info(f"{self._place} 算出来第 {taker} 个位置换上{pokemon or '一只，不知道是哪只'}")

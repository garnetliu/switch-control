"""Catch：抓打赢的这只，决定换不换。"""

import logging

from control_switch.clients import WaitTimeoutError
from control_switch.flows import Flow

from ..clients import MaxLairSwitch
from ..screens import (
    BallChanged,
    BallMenu,
    BallMenuGone,
    CatchMenu,
    DialogSwapNone,
    DialogSwapTaken,
    SwapMenu,
)
from ..session import MaxLairSession
from ..types import BALLS
from .decide_swap import DecideSwap


class Catch(Flow[MaxLairSession, MaxLairSwitch, str]):
    """普通关抓完决定要不要换成它，返回 path；首领抓完返回 select_pokemon。

    刚抓到的就是 Battle 记的这一场的对手。每台机器都要跑，共用的数据只由一台机器写。
    """

    def __init__(self, sw: MaxLairSession, switch: MaxLairSwitch):
        super().__init__(sw, switch)
        run_file = sw.run_file
        if run_file.round is None:
            raise RuntimeError("还没有开始一局，不能抓")
        self._wins = run_file.round.wins
        # 刚抓到的，中文名，没认出来是空的
        self._caught = run_file.opponent
        self._is_boss = self._wins == run_file.BOSS_WINS

    def run(self) -> str:
        logging.info(f"catch => 第 {self._wins + 1} 场")
        self._throw_ball()
        if not self._is_boss:
            self._swap()
        run_file = self._sw.run_file
        run_file.add_win(self._switch.name)
        # 下一步要看打赢了几场，等记好了再走
        run_file.all_ready.wait()
        return "select_pokemon" if self._is_boss else "path"

    # 扔球

    def _throw_ball(self) -> None:
        """选「捕捉」，换到要用的球，扔出去，记下还剩几个。"""
        controller = self._switch.controller
        self.wait_for(CatchMenu())
        menu = self.press_until(lambda: controller.click("A", 0), BallMenu())
        data = self._sw.run_file.machine(self._switch.name)
        menu = self._choose_ball(
            menu,
            data.boss_ball if self._is_boss else data.pokemon_ball,
        )
        ball, count = menu.ball(), menu.count()
        self.press_until(lambda: controller.click("A", 0), BallMenuGone())
        logging.info(f"扔了{ball}，扔之前有 {'没读到' if count is None else count} 个")
        if count is not None:
            self._save_ball_count(ball, count - 1)

    def _choose_ball(self, menu: BallMenu, ball: str) -> BallMenu:
        """一直按左，换到 ball，返回停下来的画面。转了一圈没有这种球的，用停下来的那种。"""
        first = menu.ball()
        for _ in BALLS:
            if menu.ball() == ball:
                return menu
            try:
                menu = self.press_until(
                    lambda: self._switch.controller.click("DLEFT", 0),
                    BallChanged(menu.ball()),
                )
            except WaitTimeoutError:
                # 只有一种球，按了也不会变
                break
            if menu.ball() == first:
                break
        logging.warning(f"没有{ball}，用{menu.ball()}")
        self._save_ball_count(ball, 0)
        return menu

    def _save_ball_count(self, ball: str, count: int) -> None:
        """记下 ball 还有几个。抓首领和抓普通的用同一种球时，两个数量都改。"""
        run_file, machine = self._sw.run_file, self._switch.name
        data = run_file.machine(machine)
        run_file.update_machine(
            machine,
            boss_ball_count=count if data.boss_ball == ball else None,
            pokemon_ball_count=count if data.pokemon_ball == ball else None,
        )

    # 换不换

    def _swap(self) -> None:
        """回答换不换，换按 A，不换按 B，一直按到有人换了，或者没有人换。"""
        menu = SwapMenu()
        self.wait_for(menu)
        self._save_hps(menu)
        swapping = DecideSwap(self._sw, self._switch, "catch", self._place).run()
        logging.info(f"{'换成' if swapping else '不换成'}刚抓到的{self._caught}")
        button = "A" if swapping else "B"
        taken = DialogSwapTaken()
        reached = self.press_until(
            lambda: self._switch.controller.click(button, 0),
            taken,
            DialogSwapNone(),
        )
        if reached is taken:
            self._record_swap(swapping)

    def _save_hps(self, menu: SwapMenu) -> None:
        """记下四只的血量。画面上第一行是自己，后面是别人，按位置排。"""
        run_file = self._sw.run_file
        own = run_file.position(self._switch.name)
        positions = sorted(
            range(1, run_file.PLAYERS + 1),
            key=lambda position: position != own,
        )
        run_file.save_hps(
            self._switch.name,
            dict(zip(positions, menu.hps(), strict=True)),
        )

    def _record_swap(self, swapping: bool) -> None:
        """记下队伍里换上了刚抓到的。swapping 是这台机器换，再记进自己用过的宝可梦。"""
        run_file, machine = self._sw.run_file, self._switch.name
        run_file.save_swap(machine, self._caught)
        if swapping:
            run_file.add_used_pokemon(machine, self._caught)

    @property
    def _place(self) -> str:
        """现在在哪里，写法和 PokemonData.events 的位置一样：打赢的这一层的节点。"""
        route = self._sw.run_file.route
        if route is None:
            raise RuntimeError("还没有路线图，不知道在哪里")
        return f"{self._wins + 1}-{route.path[self._wins]}"

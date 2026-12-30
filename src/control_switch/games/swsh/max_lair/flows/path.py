"""Path：沿着路线走到下一场战斗。"""

import logging
from collections.abc import Callable
from functools import partial

from control_switch.flows import Flow
from control_switch.screens import Screen

from ..clients import MaxLairSwitch
from ..screens import (
    BackpackerMenu,
    BackpackerMenuGone,
    DialogBerry,
    DialogBerryGone,
    DialogScientistGift,
    DialogScientistNoSwap,
    ForkCursor,
    ForkCursorGone,
    PokemonAppeared,
    ScientistMenu,
    ScientistMenuGone,
)
from ..session import MaxLairSession
from ..types import ScientistGift
from .decide_swap import DecideSwap


class Path(Flow[MaxLairSession, MaxLairSwitch, str]):
    """走岔路口，处理路上的研究员、背包客、树果，进入战斗时返回 battle。

    从打赢了几场知道现在在第几层：打赢 0 场在起点，打赢 3 场在第 3 层，后面是首领，没有岔路口。
    """

    def __init__(self, sw: MaxLairSession, switch: MaxLairSwitch):
        super().__init__(sw, switch)
        run_file = sw.run_file
        self._route = run_file.chosen_route
        # 起点、三层、首领各在第几列
        columns = (0, *self._route.path, 0)
        # 现在在第几层第几列、要走到第几列
        self._start = (run_file.round.wins, columns[run_file.round.wins])
        self._target = columns[run_file.round.wins + 1]
        # 选过岔路口了没有；最后一段没有岔路口，也是没选过
        self._chosen = False
        # 选岔路口时倒计时到了，不确定走的是哪条路
        self._is_road_unsure = False
        # 位置 → 在那里遇到的事件，写法和 PokemonData.events 一样，同一种只记一次
        self._met: dict[str, list[str]] = {}

    def run(self) -> str:
        self._sw.run_file.save_step(self._switch.name, "path")
        logging.info(f"path => 从第 {self._start[0]} 层第 {self._start[1] + 1} 列往前走")
        step = "path"
        while step == "path":
            step = self.wait_for(*self._cases())
        self._save_events()
        return step

    def _save_events(self) -> None:
        """这一段路走完了，把节点和路上遇到的事件交给事件表：没有的写进去，有的核对。由负责读的那台做。

        没有 seed 的不知道是哪个布局，不写。
        """
        layout = self._route.layout
        if layout is None or not self._sw.run_file.is_reader(self._switch.name):
            return
        if self._has_fork and not self._chosen:
            # 没看到岔路口，分不出是在节点还是在路上遇到的
            return
        places = [self._node] if self._is_road_unsure else [self._node, self._road]
        for place in places:
            self._sw.pokemon.save_events(
                self._route.map_type, layout, place, self._met.get(place, [])
            )

    def _meet(self, event: str) -> None:
        """记下在现在的位置遇到了 event。"""
        events = self._met.setdefault(self._place, [])
        if event not in events:
            events.append(event)

    def _cases(self) -> list[tuple[Screen, Callable[[], str]]]:
        """路上等的画面和等到之后做什么，做完返回下一步：进入战斗的是 battle，别的是 path，接着往前走。"""
        backpacker = BackpackerMenu()
        cases: list[tuple[Screen, Callable[[], str]]] = [
            (PokemonAppeared(), lambda: "battle"),
            (backpacker, lambda: self._take_item(backpacker)),
            (ScientistMenu(), self._answer_scientist),
            (DialogBerry(), self._skip_berry),
        ]
        if not self._chosen and self._has_fork:
            cursor = ForkCursor(self._route.map_type, self._start)
            cases.append((cursor, lambda: self._choose_fork(cursor)))
        return cases

    # 岔路口

    def _choose_fork(self, cursor: ForkCursor) -> str:
        """把箭头移到要走的那条路，按 A。中途倒计时到了，游戏自己选，箭头就没有了，不再移。"""
        self._chosen = True
        controller = self._switch.controller
        gone = ForkCursorGone(self._route.map_type, self._start)
        while (current := cursor.column()) != self._target:
            x = controller.STICK_MAX if self._target > current else -controller.STICK_MAX
            cursor = ForkCursor(self._route.map_type, self._start, current)
            push = partial(controller.stick, "LEFT", x, 0, self._sw.config.stick_hold)
            if self.press_until(push, cursor, gone) is gone:
                logging.warning("岔路口还没选好，倒计时就到了")
                self._is_road_unsure = True
                return "path"
        self.press_until(lambda: controller.click("A", 0), gone)
        logging.info(f"岔路口选了第 {self._start[0] + 1} 层第 {self._target + 1} 列")
        return "path"

    # 背包客

    def _take_item(self, menu: BackpackerMenu) -> str:
        """拿第一样道具。"""
        self._meet("backpacker")
        logging.info(f"{self._place} 遇到了背包客，道具：{'、'.join(menu.items())}")
        self.press_until(lambda: self._switch.controller.click("A", 0), BackpackerMenuGone())
        return "path"

    # 树果

    def _skip_berry(self) -> str:
        """按掉树果的对话。"""
        self._meet("berry")
        logging.info(f"{self._place} 有树果")
        self.press_until(lambda: self._switch.controller.click("A", 0), DialogBerryGone())
        return "path"

    # 研究员

    def _answer_scientist(self) -> str:
        """回答研究员换不换，换按 A，不换按 B；再等研究员说换给谁，或者没有人换。"""
        self._meet("scientist")
        swapping = DecideSwap(self._sw, self._switch, "scientist", self._place).run()
        logging.info(f"{self._place} 遇到了研究员，{'换' if swapping else '不换'}")
        button = "A" if swapping else "B"
        self.press_until(lambda: self._switch.controller.click(button, 0), ScientistMenuGone())
        gift = DialogScientistGift()
        self.wait_for(
            (gift, lambda: self._record_gift(gift, swapping)),
            (DialogScientistNoSwap(), lambda: self._check_gift("")),
        )
        return "path"

    def _record_gift(self, dialog: DialogScientistGift, swapping: bool) -> None:
        """记下研究员实际给了哪只、给了谁。swapping 是这台机器换，再记进自己用过的宝可梦。"""
        run_file, machine = self._sw.run_file, self._switch.name
        shown = dialog.pokemon(self._sw.pokemon)
        name = self._full_name(shown)
        run_file.add_gift(machine, ScientistGift(self._place, shown, dialog.trainer()))
        self._check_gift(shown)
        # swaps 里没有这一次的，换之前不知道给哪只，读到了才能写进队伍
        if run_file.find_swap("scientist", self._place) is None and run_file.swap_taker:
            run_file.replace_member(machine, run_file.swap_taker, name)
        if swapping:
            run_file.add_used_pokemon(machine, name)

    def _check_gift(self, shown: str) -> None:
        """研究员给的 shown（画面上的名字，没有人换是空的）和 swaps 里记的不一样就写警告，没记的不比。"""
        run_file, data = self._sw.run_file, self._sw.pokemon
        swap = run_file.find_swap("scientist", self._place)
        if swap is None or swap.taker is None or not run_file.is_reader(self._switch.name):
            return
        name_id = data.find_rental(swap.taken)
        expected = "" if name_id is None else data.pokemon(name_id).card_name
        if shown != expected:
            logging.warning(
                f"{self._place} 的研究员应该给{expected or '不出去'}，实际{f'给了{shown}' if shown else '没有人换'}"
            )

    def _full_name(self, shown: str) -> str:
        """画面上的名字 shown 不带样子；按 seed 算到过这只的，返回带样子的名字。"""
        expected: set[str] = set()
        for swap in self._sw.run_file.swaps:
            expected.add(swap.pokemon)
            if swap.if_skipped is not None:
                expected.add(swap.if_skipped.pokemon)
        return next(
            (
                pokemon.name
                for pokemon in self._sw.pokemon.rentals.values()
                if pokemon.card_name == shown and pokemon.name in expected
            ),
            shown,
        )

    @property
    def _place(self) -> str:
        """现在在哪里，写法和 PokemonData.events 的位置一样：选岔路口之前是节点，之后是走的那段路。"""
        return self._road if self._chosen else self._node

    @property
    def _node(self) -> str:
        """出发的节点。"""
        row, column = self._start
        return f"{row}-{column}"

    @property
    def _road(self) -> str:
        """从出发的节点到要走到的节点的那段路。"""
        return f"{self._node}>{self._start[0] + 1}-{self._target}"

    @property
    def _has_fork(self) -> bool:
        """这一段有没有岔路口：第 3 层到首领没有。"""
        return self._start[0] < len(self._route.path)

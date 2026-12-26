"""UseMove：轮到自己时，选一个招式用出去。"""

import logging
from functools import partial

from control_switch.clients import FlowError
from control_switch.flows import Flow, MenuMoveCursor
from control_switch.types import Button

from ..clients import MaxLairSwitch, War
from ..screens import (
    ActionChosen,
    DialogMoveBlocked,
    DynamaxSelected,
    MoveMenu,
    TargetCursorMoved,
    TargetMenu,
)
from ..session import MaxLairSession
from ..types import MoveChoice


class UseMove(Flow[MaxLairSession, MaxLairSwitch, None]):
    """从战斗菜单或者招式列表开始，按 war 算出来的选招式、极巨化、选对象。

    招式用不了的，在 war 里去掉它就结束，招式列表回来之后 Battle 会再选一次。
    中途倒计时到了，游戏自己选了，就不再选。
    """

    def __init__(self, sw: MaxLairSession, switch: MaxLairSwitch, war: War):
        super().__init__(sw, switch)
        self._war = war

    def run(self) -> None:
        menu = MoveMenu()
        controller = self._switch.controller
        if self.press_until(lambda: controller.click("A", 0), menu, ActionChosen()) is not menu:
            self._warn_timed_out()
            return
        choice = self._choose(menu)
        if choice.dynamax and not self._dynamax():
            return
        row = menu.row(choice.index, self._war.move_count)
        if not MenuMoveCursor(self._sw, self._switch, MoveMenu(), row, gone=ActionChosen()).run():
            self._warn_timed_out()
            return
        blocked, target = DialogMoveBlocked(), TargetMenu()
        reached = self.press_until(
            lambda: controller.click("A", 0), blocked, target, ActionChosen()
        )
        if reached is target:
            if not self._choose_target(target):
                return
            reached = self.press_until(lambda: controller.click("A", 0), blocked, ActionChosen())
        if reached is blocked:
            logging.info(f"{choice.name}用不了，换一个招式")
            self._war.block(choice.index)

    def _choose(self, menu: MoveMenu) -> MoveChoice:
        """算出用哪个招式，写进日志。一个能用的都没有抛 FlowError。"""
        # 百变怪没变身，只有「变身」一个招式：场上有化学变化气体
        if menu.has_one_move():
            self._war.has_gas = True
        pp = menu.pp(self._war.move_count)
        choice = self._war.best_move(pp, menu.can_dynamax())
        if choice is None:
            raise FlowError(f"没有能用的招式，PP 是 {pp}", menu.screenshot)
        score = "没法算分" if choice.score is None else f"{choice.score:.2f} 分"
        logging.info(f"用{choice.name}，{score}{'，先极巨化' if choice.dynamax else ''}")
        return choice

    def _dynamax(self) -> bool:
        """把光标移到极巨化按钮上按 A，等换成极巨招式。游戏自己选了返回 False。"""
        controller = self._switch.controller
        push = partial(
            controller.stick, "LEFT", -controller.STICK_MAX, 0, self._sw.config.stick_hold
        )
        selected, menu = DynamaxSelected(), MoveMenu()
        if (
            self.press_until(push, selected, ActionChosen()) is not selected
            or self.press_until(lambda: controller.click("A", 0), menu, ActionChosen()) is not menu
        ):
            self._warn_timed_out()
            return False
        self._war.dynamax()
        return True

    def _choose_target(self, menu: TargetMenu) -> bool:
        """把光标移到能选的卡片上，游戏自己选了返回 False。

        光标在的卡片不能选（例如只能给自己用的招式，光标一开始在对手上）：往下移到自己这一排，
        再一张一张往右，到能选的为止。对象是一组的不用移。
        """
        keys: tuple[Button, ...] = ("DDOWN", "DRIGHT", "DRIGHT", "DRIGHT")
        for key in keys:
            if len(menu.cursors()) > 1 or menu.is_selectable():
                break
            moved = TargetCursorMoved(menu.cursors()[0])
            push = partial(self._switch.controller.click, key, 0)
            if self.press_until(push, moved, ActionChosen()) is not moved:
                self._warn_timed_out()
                return False
            menu = moved
        return True

    @staticmethod
    def _warn_timed_out() -> None:
        logging.warning("招式还没选好，倒计时就到了")

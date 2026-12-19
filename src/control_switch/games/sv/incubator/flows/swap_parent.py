"""SwapParent：换亲代。"""

import logging

from control_switch.clients import Device
from control_switch.flows import Flow

from ..screens import BoxCursorMoved, BoxSelecting
from ..session import IncubatorSession
from ..types import Cursor, Mon, Progress
from .box_drop import BoxDrop
from .box_goto import BoxGoto
from .box_move_cursor import BoxMoveCursor
from .choose_operation import ChooseOperation
from .give_item import GiveItem
from .move_item import MoveItem
from .switch_tab import SwitchTab
from .take_item import TakeItem


class SwapParent(Flow[IncubatorSession, None]):
    """锚点盒子第 0 行第 1 列的旧亲代 old 用操作菜单的「移动」拿起来，放到放蛋的盒子 slot 那一格，和新亲代 new 交换。

    换完旧亲代身上不能留持有物：带着持有物的操作菜单多一行「收回持有物」，「放生」不在第 4 行，后面放生会选错。
    - 新亲代是第一只性格和 nature_target 一样的：旧亲代的持有物收回包包，新亲代带上不变之石，
      之后孵出来的性格都和它一样。
    - 其余情况：旧亲代的持有物移给新亲代。
    """

    PARENT = Cursor("slots", 0, 1)
    EVERSTONE = "不变之石"

    def __init__(
        self,
        sw: IncubatorSession,
        device: Device,
        progress: Progress,
        slot: Cursor,
        old: Mon,
        new: Mon,
    ):
        super().__init__(sw, device)
        self._progress = progress
        self._slot = slot
        self._old = old
        self._new = new

    def run(self) -> None:
        sw, device, boxes = self._sw, self._device, self._progress.boxes
        controller = device.controller
        BoxGoto(sw, device, boxes.anchor).run()
        BoxMoveCursor(sw, device, self.PARENT).run()
        # 光标默认在第 0 行「移动」，打开菜单顺便看旧亲代带没带持有物
        has_item = ChooseOperation(sw, device, self.PARENT.col, 0).run()
        self.press_until(lambda: controller.click("A", 0), BoxSelecting())
        self.wait_for(BoxCursorMoved(None))
        BoxGoto(sw, device, boxes.egg).run()
        BoxMoveCursor(sw, device, self._slot).run()
        BoxDrop(sw, device).run()
        # 交换完光标还在这一格，上面是旧亲代
        assert self._old.matched is not None and self._new.matched is not None
        if self._new.matched[2] and not self._old.matched[2]:
            if has_item:
                logging.info("旧亲代的持有物收回包包")
                TakeItem(sw, device).run()
            logging.info(f"新亲代的性格是{self._new.nature}，带上{self.EVERSTONE}")
            BoxGoto(sw, device, boxes.anchor).run()
            BoxMoveCursor(sw, device, self.PARENT).run()
            GiveItem(sw, device, self.EVERSTONE).run()
            SwitchTab(sw, device, 0).run()
        elif has_item:
            logging.info("旧亲代带着持有物，移给新亲代")
            MoveItem(sw, device, boxes.anchor, self.PARENT).run()

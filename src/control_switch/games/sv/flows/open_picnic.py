"""OpenPicnic：开野餐，等桌子摆好。"""

import logging

from control_switch.clients import FlowError, RunFile, Switch
from control_switch.config import BaseConfig
from control_switch.flows import Flow
from control_switch.session import Session

from ..screens import DialogGone, DialogPrompt, Picnic, RidingPicnicDialog
from ..types import MainMenuCursor
from .dismount import Dismount
from .main_menu_move_cursor import MainMenuMoveCursor
from .open_main_menu import OpenMainMenu


class OpenPicnic(Flow[Session[BaseConfig, RunFile], Switch, None]):
    """打开主菜单，光标挪到「野餐」按 A，等桌子摆好。要从野外或者主菜单开始。

    骑着坐骑时按「野餐」会回到野外，出「骑着坐骑宝可梦时无法野餐！」的对话：按 A 关掉，下坐骑，从打开主菜单重来。
    最多试 ATTEMPTS 次；下坐骑的 PLUS 被吞了，下一次还会出这个对话，再下一次。

    野餐的画面约 1.4 秒就出来，桌子要 5.6 秒；桌子摆好之前按 Y 没反应，所以一直按 Y，
    「要结束野餐吗？」出来就是摆好了，按 B 关掉。这时人对着桌子，往前走一点按 A 就是桌子的菜单。
    """

    PICNIC = MainMenuCursor("right", 2)
    ATTEMPTS = 3

    def run(self) -> None:
        logging.info("开野餐")
        controller = self._switch.controller
        picnic, riding = Picnic(), RidingPicnicDialog()
        for _ in range(self.ATTEMPTS):
            OpenMainMenu(self._sw, self._switch).run()
            MainMenuMoveCursor(self._sw, self._switch, self.PICNIC).run()
            if self.press_until(lambda: controller.click("A", 0), picnic, riding) is picnic:
                break
            logging.info("骑着坐骑开不了野餐")
            self.press_until(lambda: controller.click("A", 0), DialogGone())
            Dismount(self._sw, self._switch).run()
        else:
            raise FlowError(f"试了 {self.ATTEMPTS} 次还是骑着坐骑，开不了野餐", self._grab())
        self.press_until(lambda: controller.click("Y", 0), DialogPrompt())
        self.press_until(lambda: controller.click("B", 0), Picnic())

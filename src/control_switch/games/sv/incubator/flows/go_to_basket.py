"""GoToBasket：从桌子前走到篮子前，打开和篮子的对话。"""

import logging

from control_switch.clients import FlowError, WaitTimeoutError
from control_switch.flows import Flow
from control_switch.games.sv.flows import BackToMainMenu, WalkToTable
from control_switch.types import Button

from ..clients import IncubatorSwitch
from ..screens import BasketEggChoice, BasketNothing
from ..session import IncubatorSession
from .clear_mons_in_front import ClearMonsInFront
from .start_picnic import StartPicnic


class GoToBasket(Flow[IncubatorSession, IncubatorSwitch, None]):
    """从桌子前走到篮子前，按 A 打开和篮子的对话，结束时对话开着。

    站没站在篮子前没有画面可以判定，只能看对话打不打得开。打不开就是走偏了：结束野餐重新开，走到桌子前再走一次，
    最多走 ATTEMPTS 次。三明治的效果还在，不用重做。
    """

    ATTEMPTS = 3
    # 重新开野餐走到桌子前之后，停几秒再接着走
    TABLE_WAIT = 0.48
    # 走到篮子前的路线：(按键, 按完等几秒) 或 (左摇杆 x, y, 推几秒, 推完等几秒)。
    # 先收起坐骑，绕过桌子，转向篮子，靠近，中间按 L 转镜头
    ROUTE: tuple[tuple[Button, float] | tuple[float, float, float, float], ...] = (
        ("PLUS", 0.84),
        (0.0, 1.0, 0.32, 0.48),
        (-1.0, 0.0, 0.08, 0.48),
        ("L", 0.48),
        (0.0, 1.0, 0.32, 0.48),
        (1.0, 0.0, 0.08, 0.48),
        ("L", 0.48),
        (0.0, 1.0, 0.64, 0.48),
        (1.0, 0.0, 0.08, 0.48),
        ("L", 0.48),
        (0.0, 1.0, 0.32, 0.48),
        (1.0, 0.0, 0.08, 0.48),
        ("L", 0.48),
        (0.0, 1.0, 0.8, 0.48),
        (0.0, -1.0, 0.2, 0.48),
        (0.0, 1.0, 0.08, 0.48),
        ("L", 0.48),
    )

    def run(self) -> None:
        for attempt in range(1, self.ATTEMPTS + 1):
            self._walk()
            ClearMonsInFront(self._sw, self._switch).run()
            if self._open_dialog():
                return
            logging.warning(f"第 {attempt} 次没走到篮子前")
            if attempt < self.ATTEMPTS:
                self._back_to_table()
        raise FlowError(
            f"走了 {self.ATTEMPTS} 次都没走到篮子前，请确认游戏设置里「镜头辅助」是开的",
            self._grab(),
        )

    def _walk(self) -> None:
        """照 ROUTE 从桌子前走到篮子前。"""
        logging.info("走到篮子前")
        controller = self._switch.controller
        full = controller.STICK_MAX
        for step in self.ROUTE:
            if len(step) == 2:
                button, wait = step
                controller.click(button, wait)
            else:
                x, y, hold, wait = step
                controller.stick("LEFT", round(x * full), round(y * full), hold)
                self._sw.pause(wait)

    def _open_dialog(self) -> bool:
        """一直按 A，直到问要不要领走蛋，或者篮子里什么都没有；等不到就是没站在篮子前，返回 False。"""
        try:
            self.press_until(
                lambda: self._switch.controller.click("A", 0), BasketEggChoice(), BasketNothing()
            )
        except WaitTimeoutError:
            return False
        return True

    def _back_to_table(self) -> None:
        """退到主菜单（在野餐里会先结束野餐），重新开野餐，走到桌子前。"""
        BackToMainMenu(self._sw, self._switch).run()
        StartPicnic(self._sw, self._switch).run()
        WalkToTable(self._sw, self._switch).run()
        self._sw.pause(self.TABLE_WAIT)

"""TakeItem：把光标所在宝可梦的持有物收回包包。"""

from control_switch.flows import Flow
from control_switch.games.sv.screens import Dialog, DialogGone

from ..clients import IncubatorSwitch
from ..session import IncubatorSession
from .switch_tab import SwitchTab


class TakeItem(Flow[IncubatorSession, IncubatorSwitch, None]):
    """切到「持有物」模式按 A 出菜单（移动、更换、收回、取消），选第 2 行「收回」，直接收回，没有对话。
    做完停在「持有物」模式。
    """

    # 菜单里往下几下是「收回」，两下方向键之间等几秒
    TAKE_PRESSES = 2
    PRESS_WAIT = 0.3

    def run(self) -> None:
        controller = self._switch.controller
        SwitchTab(self._sw, self._switch, 1).run()
        self.press_until(lambda: controller.click("A", 0), Dialog())
        # 这个菜单认不出选中的是哪一行，光标默认在第 0 行「移动」，按固定的次数
        for _ in range(self.TAKE_PRESSES):
            controller.click("DDOWN", self.PRESS_WAIT)
        controller.click("A", 0)
        self.wait_for(DialogGone())

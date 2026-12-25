"""ClosePicnic：结束野餐，回到野外。"""

import logging

from control_switch.clients import RunFile, Switch
from control_switch.config import BaseConfig
from control_switch.flows import Flow
from control_switch.session import Session

from ..screens import DialogGone, DialogPrompt, Overworld


class ClosePicnic(Flow[Session[BaseConfig, RunFile], Switch, None]):
    """野餐时按 Y 出「要结束野餐吗？」，按 A 选「是」，等回到野外。要从野餐的画面开始。

    回到野外之后左边会先显示一会儿队伍得到的经验，这时认不出野外；按 A 只按到对话框关掉，等野外时不再按，
    不然会在野外按 A。
    """

    def run(self) -> None:
        logging.info("结束野餐")
        controller = self._switch.controller
        self.press_until(lambda: controller.click("Y", 0), DialogPrompt())
        self.press_until(lambda: controller.click("A", 0), DialogGone())
        self.wait_for(Overworld())

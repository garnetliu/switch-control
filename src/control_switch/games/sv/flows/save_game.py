"""SaveGame：主菜单开着时存档。"""

import logging

from control_switch.clients import RunFile, Switch
from control_switch.config import BaseConfig
from control_switch.flows import Flow
from control_switch.session import Session

from ..screens import DialogGone, DialogNextPage, DialogPrompt


class SaveGame(Flow[Session[BaseConfig, RunFile], Switch, None]):
    """按 R 出「要保存目前为止的冒险记录吗」，按 A 选「是」；等「完好地写下了记录！」出来，按 B 让它消失。

    要从主菜单开始，存完还在主菜单。
    """

    def run(self) -> None:
        logging.info("存档")
        controller = self._switch.controller
        self.press_until(lambda: controller.click("R", 0), DialogPrompt())
        controller.click("A", 0)
        self.wait_for(DialogNextPage())
        self.press_until(lambda: controller.click("B", 0), DialogGone())
        logging.info("存好了")

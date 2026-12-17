"""SaveGame：在野外存档，存完回到野外。"""

import logging

from control_switch.config import BaseConfig
from control_switch.flows import Flow
from control_switch.session import Session

from ..screens import DialogNextPage, DialogPrompt, MainMenu, Overworld


class SaveGame(Flow[Session[BaseConfig], None]):
    """野外按 X 开主菜单；按 R 出「要保存目前为止的冒险记录吗」，按 A 选「是」；
    等「完好地写下了记录！」出来，一直按 B 关掉对话、关掉菜单，回到野外。要从野外开始。
    """

    def run(self) -> None:
        logging.info("存档")
        controller = self._device.controller
        self._sw.press_until(self._device, lambda: controller.click("X", 0), MainMenu())
        self._sw.press_until(self._device, lambda: controller.click("R", 0), DialogPrompt())
        controller.click("A", 0)
        self._sw.wait_for(self._device, DialogNextPage())
        self._sw.press_until(self._device, lambda: controller.click("B", 0), Overworld())
        logging.info("存好了")

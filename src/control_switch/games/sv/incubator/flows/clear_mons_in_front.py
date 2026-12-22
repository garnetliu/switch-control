"""ClearMonsInFront：篮子前有宝可梦挡着时吹口哨让它们让开。"""

import logging

from control_switch.clients import FlowError, WaitTimeoutError
from control_switch.flows import Flow

from ..clients import IncubatorSwitch
from ..screens import PicnicChatHintGone
from ..session import IncubatorSession


class ClearMonsInFront(Flow[IncubatorSession, IncubatorSwitch, None]):
    """面前有宝可梦挡着时，吹口哨（R）等它们让开，每次最多等 PicnicChatHintGone.timeout 秒。"""

    # 最多吹几次口哨
    MAX_WHISTLES = 40

    def run(self) -> None:
        for _ in range(self.MAX_WHISTLES):
            try:
                self.wait_for(PicnicChatHintGone())
                return
            except WaitTimeoutError:
                logging.info("有宝可梦挡在前面，吹口哨")
                self._switch.controller.click("R", 0)
        raise FlowError(f"吹了 {self.MAX_WHISTLES} 次口哨，前面的宝可梦还是没让开", self._grab())

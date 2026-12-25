"""Dismount：下坐骑。"""

import logging

from control_switch.clients import RunFile, Switch
from control_switch.config import BaseConfig
from control_switch.flows import Flow
from control_switch.session import Session


class Dismount(Flow[Session[BaseConfig, RunFile], Switch, None]):
    """在野外骑着坐骑时按 PLUS 下来，等下坐骑的动画放完。没骑着时按 PLUS 会骑上，要确定骑着才用。"""

    # 下坐骑的动画几秒
    WAIT = 0.8

    def run(self) -> None:
        logging.info("下坐骑")
        self._switch.controller.click("PLUS", self.WAIT)

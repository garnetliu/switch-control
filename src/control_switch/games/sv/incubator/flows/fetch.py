"""Fetch：开野餐做蛋蛋力三明治，在篮子前收蛋。"""

import logging

from control_switch.flows import Flow
from control_switch.games.sv.flows import (
    BackToOverworld,
    MakeSandwich,
)

from ..clients import IncubatorSwitch
from ..session import IncubatorSession
from ..types import TeamType
from .collect_eggs import CollectEggs
from .go_to_basket import GoToBasket
from .start_picnic import StartPicnic


class Fetch(Flow[IncubatorSession, IncubatorSwitch, str]):
    """还要拿 max_eggs 减 switch.eggs 个蛋：0 个直接去孵蛋；不是 0 就去野餐（已经在野餐里就不重开）、做三明治、走到篮子前收蛋，
    收够了退回野外，返回 hatch。要是野餐队伍（百变怪和亲代在队伍里）。
    """

    # 做的三明治：生菜加两份秘传：甜味料，蛋蛋力 Lv.3
    SANDWICH_FILLING = "生菜"
    SANDWICH_CONDIMENTS = ("秘传：甜味料", "秘传：甜味料")

    def __init__(self, sw: IncubatorSession, switch: IncubatorSwitch):
        super().__init__(sw, switch)

    def run(self) -> str:
        config = self._sw.config
        switch = self._switch
        need = config.max_eggs - switch.eggs
        logging.info(f"已经有 {switch.eggs} 个蛋，还要拿 {need} 个")
        if need <= 0:
            return TeamType.HATCH.value
        StartPicnic(self._sw, switch).run()
        MakeSandwich(self._sw, switch, self.SANDWICH_FILLING, self.SANDWICH_CONDIMENTS).run()
        GoToBasket(self._sw, switch).run()
        collected = CollectEggs(self._sw, switch, need).run()
        switch.eggs += collected
        logging.info(f"拿到 {collected} 个蛋，现在一共 {switch.eggs} 个")
        BackToOverworld(self._sw, self._switch).run()
        return TeamType.HATCH.value

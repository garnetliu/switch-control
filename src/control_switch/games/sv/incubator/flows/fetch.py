"""Fetch：开野餐做蛋蛋力三明治，在篮子前收蛋。"""

import logging

from control_switch.clients import Device
from control_switch.flows import Flow
from control_switch.games.sv.flows import BackToOverworld, MakeSandwich, OpenPicnic

from ..session import IncubatorSession
from ..types import Progress, TeamType
from .collect_eggs import BasketNotFoundError, CollectEggs


class Fetch(Flow[IncubatorSession, str]):
    """还要拿 max_eggs 减 progress.eggs 个蛋：0 个直接去孵蛋；不是 0 就退回野外、开野餐、做三明治、收蛋，
    收够了退回野外，返回 hatch。要是野餐队伍（百变怪和亲代在队伍里）。

    走到篮子前偶尔会走偏，找不到篮子就收起野餐从头再来，最多 ATTEMPTS 次。
    """

    ATTEMPTS = 3
    # 做的三明治：生菜加咸味、甜味两种秘传调味料，蛋蛋力 Lv.3
    SANDWICH_FILLING = "生菜"
    SANDWICH_CONDIMENTS = ("秘传：甜味料", "秘传：甜味料")
    # 开野餐前按 L 把镜头转到人身后，桌子摆在人面前，镜头不在身后时往前推走不到桌子
    CAMERA_WAIT = 0.72

    def __init__(self, sw: IncubatorSession, device: Device, progress: Progress):
        super().__init__(sw, device)
        self._progress = progress

    def run(self) -> str:
        config = self._sw.config
        progress = self._progress
        need = config.max_eggs - progress.eggs
        logging.info(f"已经有 {progress.eggs} 个蛋，还要拿 {need} 个")
        if need <= 0:
            return TeamType.HATCH.value
        collected = 0
        for attempt in range(self.ATTEMPTS):
            BackToOverworld(self._sw, self._device).run()
            self._device.controller.click("L", self.CAMERA_WAIT)
            OpenPicnic(self._sw, self._device).run()
            MakeSandwich(
                self._sw, self._device, self.SANDWICH_FILLING, self.SANDWICH_CONDIMENTS
            ).run()
            try:
                collected = CollectEggs(self._sw, self._device, need, collected).run()
                break
            except BasketNotFoundError as error:
                collected = error.collected
                if attempt == self.ATTEMPTS - 1:
                    raise
                logging.warning(f"找不到篮子（已经收到 {collected} 个），收起野餐重新开")
        progress.eggs += collected
        logging.info(f"拿到 {collected} 个蛋，现在一共 {progress.eggs} 个")
        BackToOverworld(self._sw, self._device).run()
        return TeamType.HATCH.value

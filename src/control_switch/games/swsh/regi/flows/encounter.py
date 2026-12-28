"""Encounter：碰石像遇到神柱，看它是不是闪光。"""

import logging
import time

from control_switch.flows import Flow
from control_switch.games.swsh.screens import DialogBlackAll, DialogBlackAllGone
from control_switch.screens import Screen

from ..clients import RegiSwitch
from ..screens import Shiny, ShinySquare, ShinyStar
from ..session import RegiSession


class Encounter(Flow[RegiSession, RegiSwitch, str | None]):
    """一直按 A 到「……出现了！」，之后不按键，看神柱出场时有没有闪光动画。

    闪光动画在「……出现了！」关掉之后、派出自己宝可梦的那句话之前。
    是闪光就发到 Discord，停在战斗里，返回 None（脚本结束）；不是就去重启。
    """

    def run(self) -> str | None:
        self._switch.encounters += 1
        logging.info(f"第 {self._switch.encounters} 次遇敌")
        self.press_until(lambda: self._switch.controller.click("A", 0), DialogBlackAll())
        appeared = time.monotonic()
        shiny = self._shiny_before(DialogBlackAllGone()) or self._shiny_before(DialogBlackAll())
        if shiny is not None:
            self._notify(shiny)
            return None
        logging.info(f"不是闪光，出场用了 {time.monotonic() - appeared:.1f} 秒")
        return "restart"

    def _shiny_before(self, end: Screen) -> Shiny | None:
        """等到 end 之前出现的闪光动画，没有出现是 None。"""
        star, square = ShinyStar(), ShinySquare()
        return self.wait_for(
            (star, lambda: star),
            (square, lambda: square),
            (end, lambda: None),
            save=self._sw.config.save_appearance,
        )

    def _notify(self, shiny: Shiny) -> None:
        """把认出闪光的那张截图发出去。"""
        message = (
            f"{self._switch.name} 第 {self._switch.encounters} 次遇到了神柱的{shiny.description}"
        )
        logging.info(message)
        self._sw.discord.send(
            f"{message}，停在战斗里", everyone=True, images=(shiny.screenshot.jpeg(),)
        )

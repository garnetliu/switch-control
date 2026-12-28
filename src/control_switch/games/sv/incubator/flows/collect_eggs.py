"""CollectEggs：站在篮子前，隔一段时间收一次蛋。"""

import logging
import time
from functools import partial

from control_switch.flows import Flow, MenuMoveCursor
from control_switch.games.sv.screens import DialogGone

from ..clients import IncubatorSwitch
from ..screens import (
    BasketDonated,
    BasketEggChoice,
    BasketNothing,
    BasketTaken,
)
from ..session import IncubatorSession
from .clear_mons_in_front import ClearMonsInFront


class CollectEggs(Flow[IncubatorSession, IncubatorSwitch, int]):
    """隔一会儿查一次篮子，收够 need 个或者过了 fetch_limit 秒为止，返回一共收到的蛋数。
    要从 GoToBasket 走到篮子前、对话开着的时候开始。

    每 CHECK_SECONDS 秒查一次（不能超过 180，不然 Switch 会休眠）；剩下的蛋比平均每次收到的还少时按比例缩短，
    最少 MIN_CHECK_SECONDS 秒。
    """

    CHECK_SECONDS = 100
    MIN_CHECK_SECONDS = 30
    # 等篮子时隔几秒按一下 L，不让 Switch 休眠
    KEEP_AWAKE_SECONDS = 30.0

    def __init__(self, sw: IncubatorSession, switch: IncubatorSwitch, need: int):
        super().__init__(sw, switch)
        self._need = need
        self._collected = 0

    def run(self) -> int:
        start = time.monotonic()
        checks = 0
        while True:
            self._talk()
            checks += 1
            if self._collected >= self._need:
                logging.info(f"收够了 {self._need} 个蛋")
                return self._collected
            if time.monotonic() - start > self._sw.config.fetch_limit:
                logging.info("等了太久，不等了")
                return self._collected
            average = self._collected / checks
            remaining = self._need - self._collected
            seconds = (
                self.CHECK_SECONDS
                if remaining >= average
                else max(int(remaining * self.CHECK_SECONDS / average), self.MIN_CHECK_SECONDS)
            )
            logging.info(
                f"收到 {self._collected} 个蛋，平均每次 {average:.1f} 个，等 {seconds} 秒再查"
            )
            self._wait(seconds)
            ClearMonsInFront(self._sw, self._switch).run()

    def _talk(self) -> None:
        """和篮子说一次话，收下的蛋加进 _collected，收够了之后再有蛋就捐给学院。

        一直按 A（对话已经开着就接着往下翻），直到问要不要领走蛋，或者篮子里什么都没有了：
        问领走、还没收够就选「是」，看到「已领走蛋。」才算收下一个；收够了就选「否」，再按 A 捐给学院（箭头默认在「是」）；
        处理完接着往下翻，等下一个蛋或者什么都没有了。什么都没有了就按 A 到对话框关掉。
        """
        press_a = partial(self._switch.controller.click, "A", 0)
        logging.info("去和篮子说话")
        egg, nothing = BasketEggChoice(), BasketNothing()
        reached = self.press_until(press_a, egg, nothing)
        while reached is egg:
            if self._collected < self._need:
                MenuMoveCursor(self._sw, self._switch, egg, egg.YES).run()
                self.press_until(press_a, BasketTaken())
                self._collected += 1
                logging.info(f"收下一个蛋 {self._collected}/{self._need}")
            else:
                logging.info("蛋已经够了，捐给学院")
                MenuMoveCursor(self._sw, self._switch, egg, egg.NO).run()
                # 选「否」后问捐不捐给学院，箭头默认在「是」，一直按 A 到捐掉
                self.press_until(press_a, BasketDonated())
            reached = self.press_until(press_a, egg, nothing)
        self.press_until(press_a, DialogGone())
        logging.info("和篮子说完话了")

    def _wait(self, seconds: int) -> None:
        """等 seconds 秒，期间每隔 KEEP_AWAKE_SECONDS 秒按一下 L，不让 Switch 休眠。"""
        deadline = time.monotonic() + seconds
        while (remaining := deadline - time.monotonic()) > 0:
            self._switch.controller.click("L", 0)
            self._sw.pause(min(self.KEEP_AWAKE_SECONDS, remaining))

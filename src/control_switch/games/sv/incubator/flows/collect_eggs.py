"""CollectEggs：从桌子前走到篮子前，隔一段时间收一次蛋。"""

import logging
import time

from control_switch.clients import WaitTimeoutError
from control_switch.flows import Flow
from control_switch.games.sv.screens import Dialog, DialogPrompt
from control_switch.types import Button

from ..clients import IncubatorSwitch
from ..screens import BasketQuiet, PicnicChatHintGone
from ..session import IncubatorSession


class BasketNotFoundError(RuntimeError):
    """和篮子说话时连着 MAX_QUIET 次都没有对话框；collected 是到这时一共收到的蛋数。"""

    def __init__(self, collected: int):
        super().__init__("连着几次都没有对话框，找不到篮子，请确认游戏设置里「镜头辅助」是开的")
        self.collected = collected


class CollectEggs(Flow[IncubatorSession, IncubatorSwitch, int]):
    """从桌子正前方走到篮子前，隔一会儿查一次篮子，收够 need 个或者过了 fetch_limit 秒为止，返回一共收到的蛋数。

    照 PokemonAutomation 的 collect_eggs_after_sandwich、check_basket_to_collect_eggs。
    每 CHECK_SECONDS 秒查一次（不能超过 180，不然 Switch 会休眠）；剩下的蛋比平均每次收到的还少时按比例缩短，
    最少 MIN_CHECK_SECONDS 秒。collected 是之前（找不到篮子重来之前）已经收到的。
    """

    # 走到篮子前的路线：(按键, 按完等几秒) 或 (左摇杆 x, y, 推几秒, 推完等几秒)。
    # 先收起坐骑，绕过桌子，转向篮子，靠近，中间按 L 转镜头
    ROUTE: tuple[tuple[Button, float] | tuple[float, float, float, float], ...] = (
        ("PLUS", 0.84),
        (0.0, 1.0, 0.32, 0.48),
        (-1.0, 0.0, 0.08, 0.48),
        ("L", 0.48),
        (0.0, 1.0, 0.32, 0.48),
        (1.0, 0.0, 0.08, 0.48),
        ("L", 0.48),
        (0.0, 1.0, 0.64, 0.48),
        (1.0, 0.0, 0.08, 0.48),
        ("L", 0.48),
        (0.0, 1.0, 0.32, 0.48),
        (1.0, 0.0, 0.08, 0.48),
        ("L", 0.48),
        (0.0, 1.0, 0.8, 0.48),
        (0.0, -1.0, 0.2, 0.48),
        (0.0, 1.0, 0.08, 0.48),
        ("L", 0.48),
    )
    CHECK_SECONDS = 100
    MIN_CHECK_SECONDS = 30
    # 等篮子时隔几秒按一下 L，不让 Switch 休眠
    KEEP_AWAKE_SECONDS = 30.0
    # 和篮子说一次话最多几秒
    TALK_LIMIT = 300.0
    # 连着几次没有对话框就当找不到篮子
    MAX_QUIET = 10
    # 对话按完、选择框按完各等几秒
    DIALOG_WAIT = 0.24
    PROMPT_WAIT = 0.64
    # 认不出画面时右摇杆往左推几秒转一下视角
    TURN_SECONDS = 0.24
    # 面前的宝可梦最多吹几次口哨
    MAX_WHISTLES = 40

    def __init__(self, sw: IncubatorSession, switch: IncubatorSwitch, need: int, collected: int):
        super().__init__(sw, switch)
        self._need = need
        self._collected = collected

    def run(self) -> int:
        self._walk_to_basket()
        start = time.monotonic()
        checks = 0
        while True:
            self._clear_mons_in_front()
            self._check_basket()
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

    def _walk_to_basket(self) -> None:
        controller = self._switch.controller
        full = controller.STICK_MAX
        for step in self.ROUTE:
            if len(step) == 2:
                button, wait = step
                controller.click(button, wait)
            else:
                x, y, hold, wait = step
                controller.stick("LEFT", round(x * full), round(y * full), hold)
                self._sw.pause(wait)

    def _clear_mons_in_front(self) -> None:
        """篮子前有宝可梦挡着时，吹口哨（R）等它们让开，每次最多等 PicnicChatHintGone.timeout 秒。"""
        for _ in range(self.MAX_WHISTLES):
            try:
                self.wait_for(PicnicChatHintGone())
                return
            except WaitTimeoutError:
                logging.info("有宝可梦挡在前面，吹口哨")
                self._switch.controller.click("R", 0)
        raise RuntimeError(f"吹了 {self.MAX_WHISTLES} 次口哨，前面的宝可梦还是没让开")

    def _look(self) -> str:
        """篮子前现在是什么画面：none 没有对话框、prompt 选择框、dialog 普通对话；看了 BasketQuiet.timeout 秒认不出是 unknown。"""
        try:
            state = self.wait_for(
                (BasketQuiet(), lambda: "none"),
                (DialogPrompt(), lambda: "prompt"),
                (Dialog(), lambda: "dialog"),
            )
        except WaitTimeoutError:
            return "unknown"
        assert state is not None
        return state

    def _check_basket(self) -> None:
        """和篮子说话收蛋，收到的加进 _collected。

        没有对话框：还没说过话就按 A 去说话，说过了就结束；连着 MAX_QUIET 次都没有对话框抛 BasketNotFoundError。
        普通对话按 B；选择框蛋没收够按 A 收下，收够了按 B 拒绝、之后再出现的确认选择框按 A；认不出画面就转一下视角。
        """
        controller = self._switch.controller
        checked = False
        quiet = 0
        last_prompt: Button | None = None
        pending_refuse = False
        start = time.monotonic()
        while True:
            if time.monotonic() - start > self.TALK_LIMIT:
                raise RuntimeError(f"{self.TALK_LIMIT:.0f} 秒了还在收篮子里的蛋")
            state = self._look()
            if state != "none":
                quiet = 0
            if state == "none":
                quiet += 1
                last_prompt = None
                if quiet >= self.MAX_QUIET:
                    raise BasketNotFoundError(self._collected)
                if checked:
                    logging.info("和篮子说完话了")
                    return
                logging.info("去和篮子说话")
                controller.click("A", self.DIALOG_WAIT)
            elif state == "dialog":
                last_prompt = None
                controller.click("B", self.DIALOG_WAIT)
                checked = True
            elif state == "prompt":
                if last_prompt is not None:
                    logging.warning("连着出了两次选择框，重复上一次按的键")
                    controller.click(last_prompt, self.PROMPT_WAIT)
                elif pending_refuse:
                    logging.info("确认不要这个蛋")
                    controller.click("A", self.PROMPT_WAIT)
                    pending_refuse = False
                elif self._collected < self._need:
                    self._collected += 1
                    logging.info(f"收下一个蛋 {self._collected}/{self._need}")
                    controller.click("A", self.PROMPT_WAIT)
                    last_prompt = "A"
                else:
                    logging.info("蛋已经够了，不要这个蛋")
                    controller.click("B", self.PROMPT_WAIT)
                    last_prompt = "B"
                    pending_refuse = True
            else:
                logging.warning("没认出画面，转一下视角再看")
                controller.stick("RIGHT", -controller.STICK_MAX, 0, self.TURN_SECONDS)

    def _wait(self, seconds: int) -> None:
        """等 seconds 秒，期间每隔 KEEP_AWAKE_SECONDS 秒按一下 L，不让 Switch 休眠。"""
        deadline = time.monotonic() + seconds
        while (remaining := deadline - time.monotonic()) > 0:
            self._switch.controller.click("L", 0)
            self._sw.pause(min(self.KEEP_AWAKE_SECONDS, remaining))

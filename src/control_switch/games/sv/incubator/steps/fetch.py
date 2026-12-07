"""拿蛋：开野餐、做三明治、在篮子前收蛋，收够了退回野外去孵蛋。

做三明治和收蛋照 PokemonAutomation 的 eat_egg_sandwich_at_picnic、collect_eggs_after_sandwich，
从 egg 脚本搬过来。
"""

import logging
import time
from typing import Literal

from control_switch.actions import capture
from control_switch.actions.follow import Press, Push, follow, push
from control_switch.games.sv import actions
from control_switch.games.sv import verify as sv_verify
from control_switch.games.sv.actions import sandwich

from ..session import IncubatorSession
from ..types import TeamType

BasketState = Literal["prompt", "dialog", "none", "unknown"]


class BasketNotFoundError(RuntimeError):
    """和篮子说话时连着 10 次都没有对话框；collected 是到这时一共收到的蛋数。"""

    def __init__(self, collected: int):
        super().__init__("连着 10 次都没有对话框，找不到篮子，请确认游戏设置里「镜头辅助」是开的")
        self.collected = collected


def fetch(sw: IncubatorSession) -> str:
    """还要拿 max_eggs 减 eggs 个蛋：0 个直接去孵蛋；不是 0 就退回野外、开野餐、做三明治、收蛋，收够了退回野外去孵蛋。"""
    need = sw.config.max_eggs - sw.eggs
    logging.info(f"已经有 {sw.eggs} 个蛋，还要拿 {need} 个")
    if need <= 0:
        return TeamType.HATCH
    # 走到篮子前偶尔会走偏（真机上停在对着山壁的地方），找不到篮子就收起野餐从头再来，最多来 3 次
    attempts = 3
    collected = 0
    for attempt in range(attempts):
        actions.exit_to_overworld(sw)
        _open_picnic(sw)
        if not _eat_egg_sandwich(sw):
            raise RuntimeError(
                f"做不了三明治：没有食谱 {sw.config.recipe_number}（超级花生酱三明治）或者材料不够"
            )
        try:
            collected = _collect_eggs(sw, need, collected)
            break
        except BasketNotFoundError as error:
            collected = error.collected
            if attempt == attempts - 1:
                raise
            logging.warning(f"找不到篮子（已经收到 {collected} 个），收起野餐重新开")
    sw.eggs += collected
    logging.info(f"拿到 {collected} 个蛋，现在一共 {sw.eggs} 个")
    actions.exit_to_overworld(sw)
    return TeamType.HATCH


def _open_picnic(sw: IncubatorSession) -> None:
    """在野外把镜头转到人身后，再开野餐。

    桌子摆在人面前，镜头不在身后时往前推走不到桌子（真机上走到了桌子外面）。孵蛋时每孵出一个都转过镜头，
    从放生过来镜头不一定在身后。刚回到野外时按键会被吞掉（真机上 L 没生效，镜头还在人前面），先等 1 秒。
    """
    time.sleep(1.0)
    sw.controller.click("L", 0.72)
    actions.open_picnic(sw)


# ---- 桌子前和食谱 ----


def _eat_egg_sandwich(sw: IncubatorSession) -> bool:
    """走到桌子前做超级花生酱三明治，做完吃掉。没有食谱、材料不够时返回 False。"""
    # 开了野餐，往前走到桌子前
    follow(sw, (Push(0.0, 1.0, 0.24, 0.32),))
    sandwich.clear_mons_in_front(sw)
    if not sandwich.enter_recipe_list(sw):
        return False
    if not sandwich.select_recipe(sw, sw.config.recipe_number):
        return False
    sandwich.run_sandwich_maker(sw)
    return True


# ---- 做三明治 ----


# ---- 走到篮子前收蛋 ----


def _look_at_basket(sw: IncubatorSession) -> BasketState:
    """看篮子前现在是什么画面，最多看 5 秒：选择框、要按键往下翻的对话、没有对话框，或者认不出。

    没有对话框要连着 0.5 秒都没有才算，对话切换时框可能闪一下。
    """
    config = sw.config
    deadline = time.monotonic() + 5.0
    none_since: float | None = None
    while True:
        image = capture(sw, "篮子前")
        if sv_verify.is_prompt(image, config):
            return "prompt"
        if sv_verify.is_dialog(image, config):
            return "dialog"
        now = time.monotonic()
        if not sv_verify.has_dialog_box(image, config):
            if none_since is None:
                none_since = now
            if now - none_since >= 0.5:
                return "none"
        else:
            none_since = None
            if now >= deadline:
                return "unknown"
        time.sleep(config.capture_interval)


def _check_basket(sw: IncubatorSession, need: int, collected: int) -> int:
    """和篮子说话收蛋，返回收完之后一共收到的蛋数（上游 check_basket_to_collect_eggs）。最多 300 秒。

    没有对话框：还没说过话就按 A 去说话，说过了就结束；连着 10 次都没有对话框报错，找不到篮子。
    普通对话按 B；选择框蛋没收够按 A 收下，收够了按 B 拒绝、之后再出现的确认选择框按 A；
    认不出画面就转一下视角。对话按完等 0.24 秒，选择框按完等 0.64 秒。
    """
    checked = False
    nothing = 0
    last_prompt: str | None = None
    pending_refuse = False
    start = time.monotonic()
    while True:
        if time.monotonic() - start > 300.0:
            raise TimeoutError("300 秒了还在收篮子里的蛋")
        state = _look_at_basket(sw)
        if state != "none":
            nothing = 0
        if state == "none":
            nothing += 1
            last_prompt = None
            if nothing >= 10:
                raise BasketNotFoundError(collected)
            if checked:
                logging.info("和篮子说完话了")
                return collected
            logging.info("去和篮子说话")
            sw.controller.click("A", 0.24)
        elif state == "dialog":
            last_prompt = None
            sw.controller.click("B", 0.24)
            checked = True
        elif state == "prompt":
            if last_prompt is not None:
                logging.warning("连着出了两次选择框，重复上一次按的键")
                sw.controller.click(last_prompt, 0.64)
            elif pending_refuse:
                logging.info("确认不要这个蛋")
                sw.controller.click("A", 0.64)
                pending_refuse = False
            elif collected < need:
                collected += 1
                logging.info(f"收下一个蛋 {collected}/{need}")
                sw.controller.click("A", 0.64)
                last_prompt = "A"
            else:
                logging.info("蛋已经够了，不要这个蛋")
                sw.controller.click("B", 0.64)
                last_prompt = "B"
                pending_refuse = True
        else:
            logging.warning("没认出画面，转一下视角再看")
            push(sw, "RIGHT", -1.0, 0.0, 0.24)


def _wait_for_basket(sw: IncubatorSession, seconds: int) -> None:
    """等 seconds 秒，期间每隔 30 秒按一下 L，不让 Switch 休眠。"""
    deadline = time.monotonic() + seconds
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        sw.controller.click("L", 0)
        time.sleep(min(30.0, remaining))


def _walk_to_basket(sw: IncubatorSession) -> None:
    """从桌子正前方走到篮子前。"""
    # 先收起坐骑，绕过桌子，转向篮子，靠近，中间按 L 转镜头（上游 collect_eggs_after_sandwich）
    follow(
        sw,
        (
            Press("PLUS", 0.84),
            Push(0.0, 1.0, 0.32, 0.48),
            Push(-1.0, 0.0, 0.08, 0.48),
            Press("L", 0.48),
            Push(0.0, 1.0, 0.32, 0.48),
            Push(1.0, 0.0, 0.08, 0.48),
            Press("L", 0.48),
            Push(0.0, 1.0, 0.64, 0.48),
            Push(1.0, 0.0, 0.08, 0.48),
            Press("L", 0.48),
            Push(0.0, 1.0, 0.32, 0.48),
            Push(1.0, 0.0, 0.08, 0.48),
            Press("L", 0.48),
            Push(0.0, 1.0, 0.8, 0.48),
            Push(0.0, -1.0, 0.2, 0.48),
            Push(0.0, 1.0, 0.08, 0.48),
            Press("L", 0.48),
        ),
    )


def _collect_eggs(sw: IncubatorSession, need: int, collected: int = 0) -> int:
    """从桌子前走到篮子前，隔一会儿查一次篮子，收够 need 个或者过了 fetch_limit 秒为止，返回收到的蛋数。

    每 180 秒查一次（不能超过 180，不然 Switch 会休眠）；剩下的蛋比平均每次收到的还少时按比例缩短，最少 30 秒。
    """
    config = sw.config
    _walk_to_basket(sw)
    start = time.monotonic()
    checks = 0
    while True:
        sandwich.clear_mons_in_front(sw)
        collected = _check_basket(sw, need, collected)
        checks += 1
        if collected >= need:
            logging.info(f"收够了 {need} 个蛋")
            return collected
        if time.monotonic() - start > config.fetch_limit:
            logging.info("等了太久，不等了")
            return collected
        average = collected / checks
        remaining = need - collected
        seconds = 180 if remaining >= average else max(int(remaining * 180 / average), 30)
        logging.info(f"收到 {collected} 个蛋，平均每次 {average:.1f} 个，等 {seconds} 秒再查")
        _wait_for_basket(sw, seconds)

"""scan：打开主菜单存档，马上读身边的宝可梦；没有闪光就开收一次野餐刷新再读，有闪光就推送并去抓。"""

import logging
import time

from control_switch.actions import capture
from control_switch.games.sv import verify
from control_switch.games.sv.actions import exit_to_overworld, main_menu_open, open_picnic

from ..actions import (
    close_save_dialog,
    is_outbreak_replaced,
    leave_picnic_to_menu,
    save_in_menu,
)
from ..session import OutbreakSession
from ..types import Pokemon, describe


def scan(sw: OutbreakSession) -> str:
    """打开主菜单存档，存档块一更新就读身边的宝可梦，等「存好了」的对话出来关掉。

    有要找的闪光（有没有证章、体型多大都算）：推送，然后去抓（capture）；配置里关了自动抓就停在主菜单上结束。
    这时存档已经存完，那只闪光在存档里，没抓到重启游戏它还在。
    没有：停在主菜单上直接开野餐再收起，身边的宝可梦重新生成，马上再把主菜单打开等它们生成完，再来一轮；
    三明治快过期了先去重新做。除了开收野餐、做三明治，主菜单一直开着，野生的宝可梦撞不上来。
    要刷的大量出现被游戏换掉了（每天过零点换一批）：回到 initialize 重新设。
    """
    config = sw.config
    # 新的一轮从这里开始，上一轮没出错，截图丢掉
    sw.frames.clear()
    # 上一轮收起野餐后就把主菜单开着了；刚启动、刚做完三明治也是
    if not verify.is_main_menu(capture(sw, "主菜单开着吗"), config):
        main_menu_open(sw)
    save_in_menu(sw)
    pokemon = sw.blocks.read_overworld()
    sw.rounds += 1
    logging.info(
        f"第 {sw.rounds} 轮，身边 {len(pokemon)} 只："
        + "、".join(("闪光" if p.shiny else "") + p.name for p in pokemon)
    )
    # 存档要存完才能往下走：去抓的话 capture 一开头就关游戏，存档写到一半关掉那只闪光就丢了
    close_save_dialog(sw)
    found = _wanted_shinies(sw, pokemon)
    if found:
        return _report_shinies(sw, found)
    if is_outbreak_replaced(sw):
        # 过了零点游戏把大量出现换了一批，在原地刷不到了；initialize 自己会退回野外
        logging.info("要刷的大量出现被游戏换掉了，回去重新设")
        return "initialize"
    if config.sandwich_power and (
        sw.sandwich_at is None or time.monotonic() - sw.sandwich_at >= config.sandwich_seconds
    ):
        # 做三明治要从野外开始，做的时候开收了野餐，身边的宝可梦也跟着刷新
        exit_to_overworld(sw)
        return "sandwich"
    open_picnic(sw)
    leave_picnic_to_menu(sw)
    return "scan"


def _wanted_shinies(sw: OutbreakSession, pokemon: list[Pokemon]) -> list[Pokemon]:
    """身边的闪光里要抓的：config.targets 空着是任何闪光，写了种类名就只要这些种类的。"""
    targets = sw.config.targets
    return [p for p in pokemon if p.shiny and (not targets or p.name in targets)]


def _report_shinies(sw: OutbreakSession, found: list[Pokemon]) -> str:
    """刷到闪光之后的下一步："capture"；配置里关了自动抓就推送，返回 "done"。

    去抓的话这里不推送：抓到之后 capture 推送一条就够了。
    """
    lines = [describe(p) for p in found]
    logging.info("找到了：" + "；".join(lines))
    if not sw.config.capture:
        # 不带截图：这时停在主菜单上，画面里看不到那只闪光
        sw.notifier.send_everyone("大量出现刷到闪光，已经存档\n" + "\n".join(lines))
        # 停在主菜单上：主菜单开着野生的宝可梦撞不上来，不会进战斗
        return "done"
    # capture 会重启游戏，不用先退回野外
    sw.target = found[0]
    return "capture"

"""自由模式：自己选馅料和调味料做三明治，不照食谱。"""

import logging
import re
import time

from control_switch.actions import press_until, read_stable, wait_until
from control_switch.games.sv.session import SvSession
from control_switch.verify import ImageChecker

from .maker import run_sandwich_maker
from .recipes import is_pick_arrow


def selected_item(image: ImageChecker) -> str | None:
    """自由模式的材料列表里选中的那一行的名字：选中的行底色是黄的。没有选中的行返回 None。"""
    # 一屏 10 行，第 0 行顶边的位置和每行的高度
    list_top = 0.172
    list_row = 0.0741

    def yellow(row: int) -> float:
        top = list_top + list_row * row
        return image.color_ratio(
            ((0.05, top + 0.01), (0.45, top + list_row - 0.01)),
            (20, 150, 180),
            (35, 255, 255),
            label=f"材料第{row}行",
        )

    row = max(range(10), key=yellow)
    if yellow(row) < 0.3:
        return None
    top = list_top + list_row * row
    # 选中的行底色有花纹，名字后面会多读出几个「。」
    text = image.read_text(((0.10, top), (0.37, top + list_row)), label="选中的材料")
    # 只有一个字的名字（盐、醋）读不出来，返回「？」，这样往下找的时候不会卡在这一行
    return re.sub(r"[。.·…\s]+", "", text) or "？"


def pick_item(sw: SvSession, name: str) -> None:
    """在自由模式的材料列表里往下找到 name，按 A 选上。

    列表是循环的，转回开头还没找到抛 RuntimeError。名字只有一个字的认不出来（会读成「？」），
    一开始就抛 ValueError。
    """
    if len(name) < 2:
        raise ValueError(f"材料「{name}」只有一个字，列表里读不出来（会读成「？」），选不了")
    # 一个列表里最多看多少行
    limit = 80
    first = read_stable(sw, selected_item, "自由模式选中的材料")
    current = first
    for _ in range(limit):
        if current == name:
            sw.controller.click("A", 0.6)
            logging.info(f"选了{name}")
            return
        sw.controller.click("DDOWN", 0.25)
        current = read_stable(sw, selected_item, "自由模式选中的材料")
        if current == first:
            break
    raise RuntimeError(f"自由模式的列表里没有{name}，材料可能用完了")


def make_free_sandwich(sw: SvSession, filling: str, condiments: list[str]) -> list[str]:
    """光标在食谱列表上时用：进自由模式，选一份 filling 和 condiments 里的调料，做完吃掉，返回读到的食力。

    食谱列表按 X 进自由模式，先是馅料的列表，选完按 + 到调味料的列表，再按 + 到三明治签，按 A 开始料理。
    每一下 + 和最后的 A 按完都看画面，没切过去就再按。
    只放一份馅料时盘子在正中间，和照食谱做的放法一样，用同一套放法。
    """
    sw.controller.click("X", 0)
    wait_until(sw, lambda s: selected_item(s) is not None, "自由模式的馅料列表", timeout=30.0)
    pick_item(sw, filling)
    # 馅料列表换成调味料列表：选中的那一行不再是刚选的馅料
    press_until(
        sw,
        lambda: sw.controller.click("PLUS", 0),
        lambda s: selected_item(s) not in (None, filling),
        "调味料的列表",
        interval=2.0,
    )
    for name in condiments:
        pick_item(sw, name)
    press_until(
        sw,
        lambda: sw.controller.click("PLUS", 0),
        lambda s: is_pick_arrow(s, sw),
        "选三明治签的界面",
        interval=2.0,
    )
    # 等界面画完再按 A，三明治签用默认选中的第一个
    time.sleep(0.5)
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda s: not is_pick_arrow(s, sw),
        "开始料理",
        interval=2.0,
    )
    return run_sandwich_maker(sw, read_powers=True)

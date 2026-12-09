"""剑盾的菜单：画面右侧的白色框，选中项是深色底。认出菜单的选项，把光标移到目标选项。"""

import logging
from collections.abc import Callable

from control_switch.actions.press_until import press_until
from control_switch.games.swsh.verify import menu_options, menu_selected
from control_switch.session import Session
from control_switch.types import Rect
from control_switch.verify import ImageChecker
from control_switch.verify.text import levenshtein


def move_menu_option(
    sw: Session,
    image: ImageChecker,
    target: int | str,
    move: Callable[[], None],
    what: str,
    area: Rect,
) -> int:
    """把菜单光标移到目标项，返回下标。

    target 是序号或文字；文字按编辑距离和菜单里的选项比。
    move 是移一格的操作，比如按 DDOWN 或 DUP。
    area 是找菜单的搜索范围。
    """
    options = menu_options(image, area)
    if not options:
        raise RuntimeError(f"{what}里找不到菜单")
    texts = [text for text, _ in options]
    rects = [rect for _, rect in options]

    label = None
    if isinstance(target, str):
        index = next(
            (i for i, text in enumerate(texts) if levenshtein(text, target) <= len(target) / 3),
            None,
        )
        if index is None:
            raise RuntimeError(f"{what}里找不到「{target}」，读到的选项: {texts}")
        label = texts[index]
    else:
        index = target

    for _ in range(len(rects)):
        current = menu_selected(image, rects, label=f"{what}的选中项")
        if current == index:
            if label is not None:
                logging.info(f"{what}选中了「{label}」")
            return index
        image = press_until(
            sw,
            move,
            lambda screen, before=current: (
                menu_selected(screen, rects, label=f"{what}的选中项") not in (before, -1)
            ),
            f"{what}的光标移一格",
            # 选中的底色是慢慢换过去的，换的过程中认不出选中了哪一项；隔 0.5 秒就补按会多移一格
            # （真机上大厅菜单从第 1 项直接到了第 3 项），所以隔 1 秒
            interval=1.0,
        )
    raise RuntimeError(f"{what}的光标移了 {len(rects)} 次，还是没到第 {index + 1} 项")

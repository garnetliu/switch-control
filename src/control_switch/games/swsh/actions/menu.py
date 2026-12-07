"""剑盾的菜单：画面右侧的白色框，选中项是深色底。认出菜单的选项，把光标移到目标选项。"""

import logging
from collections.abc import Callable

from control_switch.actions.press_until import press_until
from control_switch.games.swsh.verify import find_menu, selected
from control_switch.session import Session
from control_switch.types import Rect
from control_switch.verify import ImageChecker
from control_switch.verify.text import levenshtein


def menu_last_item(
    screen: ImageChecker,
    area: Rect,
    index: int = -1,
    dialog: Rect | None = None,
) -> str:
    """读 area 里的菜单第 index 项的文本，默认最后一项；没有菜单返回空字符串。

    菜单只跟着对话出现时传 dialog（对话文字的范围）：那里没有文字就当作没有菜单。
    """
    if dialog is not None and not screen.read_text(dialog, label="菜单前的对话"):
        return ""
    found = find_menu(screen, area, label="菜单")
    if found is None:
        return ""
    _, options = found
    return options[index][0] if -len(options) <= index < len(options) else ""


def menu_options(screen: ImageChecker, area: Rect) -> list[tuple[str, Rect]]:
    """area 里的菜单的选项（文字，位置），从上到下；没有菜单返回空列表。"""
    found = find_menu(screen, area, label="菜单")
    if found is None:
        return []
    _, options = found
    # 光标的箭头有时会被单独认成一行字「>」（真机上三项的传说菜单出现过），不是选项，去掉
    return [(text, rect) for text, rect in options if text.strip(" >＞›》〉")]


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
        current = selected(image, rects, label=f"{what}的选中项")
        if current == index:
            if label is not None:
                logging.info(f"{what}选中了「{label}」")
            return index
        image = press_until(
            sw,
            move,
            lambda screen, before=current: (
                selected(screen, rects, label=f"{what}的选中项") not in (before, -1)
            ),
            f"{what}的光标移一格",
            # 选中的底色是慢慢换过去的，换的过程中认不出选中了哪一项；隔 0.5 秒就补按会多移一格
            # （真机上大厅菜单从第 1 项直接到了第 3 项），所以隔 1 秒
            interval=1.0,
        )
    raise RuntimeError(f"{what}的光标移了 {len(rects)} 次，还是没到第 {index + 1} 项")

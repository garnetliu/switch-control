"""剑盾的菜单：读菜单的所有选项。只看一张截图。"""

from control_switch.games.swsh.verify.find_menu import find_menu
from control_switch.types import Rect
from control_switch.verify import ImageChecker


def menu_options(screen: ImageChecker, area: Rect) -> list[tuple[str, Rect]]:
    """area 里的菜单的选项（文字，位置），从上到下；没有菜单返回空列表。"""
    found = find_menu(screen, area, label="菜单")
    if found is None:
        return []
    _, options = found
    # 光标的箭头有时会被单独认成一行字「>」（真机上三项的传说菜单出现过），不是选项，去掉
    return [(text, rect) for text, rect in options if text.strip(" >＞›》〉")]

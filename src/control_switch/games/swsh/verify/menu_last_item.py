"""剑盾的菜单：读菜单最后一项（或指定一项）的文本。只看一张截图。"""

from control_switch.games.swsh.verify.find_menu import find_menu
from control_switch.types import Rect
from control_switch.verify import ImageChecker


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

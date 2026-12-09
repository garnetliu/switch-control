"""剑盾的菜单画面：选中项是深色底。只看一张截图。"""

from collections.abc import Sequence

import numpy as np

from control_switch.types import Rect
from control_switch.verify import ImageChecker


def menu_selected(image: ImageChecker, rects: Sequence[Rect], *, label: str) -> int:
    """多个选项里，当前选中的是第几个（从 0 开始）。

    选中项是深色底，其他是白底，所以取平均亮度最低的那个区域。
    没有哪一项明显更暗时返回 -1。
    """
    min_highlight_gap = 40
    brightness = [image.brightness(rect, label=label) for rect in rects]
    darkest = int(np.argmin(brightness))
    others = [b for i, b in enumerate(brightness) if i != darkest]
    if not others or min(others) - brightness[darkest] < min_highlight_gap:
        return -1
    return darkest

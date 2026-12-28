"""TypeIcons：上面有节点标签的画面，认标签上的属性图标。"""

from abc import ABC
from collections.abc import Mapping
from pathlib import Path
from typing import ClassVar

from control_switch.clients import Template
from control_switch.screens import Screen
from control_switch.types import Hsv, Point, Rect


class TypeIcons(Screen, ABC):
    """路线图上每个节点有一个标签，白色的属性图标加文字。属性都写数据文件里的名字，标签的位置说的都是图标的中心。"""

    ICONS: ClassVar[Mapping[str, Template]] = {
        path.stem: Template(path)
        for path in sorted((Path(__file__).parents[2] / "data" / "type_icons").glob("*.png"))
    }
    # 图标的白色
    ICON_COLOR: tuple[Hsv, Hsv] = ((0, 0, 200), (180, 50, 255))
    # 真机截图上有图标的最低 0.71，没有图标的最高 0.65
    ICON_MIN_SCORE = 0.68

    def _label(self, area: Rect) -> tuple[str, Point | None]:
        """area 里最像的标签：（属性，位置），没有是空字符串和 None。"""
        best_type, best_position, best_score = "", None, self.ICON_MIN_SCORE
        for type_id, icon in self.ICONS.items():
            found = self.screenshot.best_match(
                area, icon, label="路线图上的属性", white=self.ICON_COLOR
            )
            if found and found[0] >= best_score:
                best_type, best_position, best_score = type_id, found[1], found[0]
        return best_type, best_position

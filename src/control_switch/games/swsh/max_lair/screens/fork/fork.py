"""Fork：岔路口。"""

from control_switch.games.swsh.screens import DialogBlackNarrow
from control_switch.types import Rect

from ..type_icons import TypeIcons


class Fork(DialogBlackNarrow, TypeIcons):
    """路线图下面的黑色对话框写着「要走哪条路？」。"""

    description = "岔路口"
    TEXTS = ("要走哪条路",)
    # 选首发每人 20 秒，最多等三个人，再加镜头扫一遍路线图的 19 秒
    timeout = 120.0
    # 第一个岔路口上，第 1 层左、右两个属性图标，三种路线图的位置都在里面
    FIRST_ICONS: tuple[Rect, ...] = (
        ((0.309, 0.31), (0.382, 0.405)),
        ((0.702, 0.29), (0.749, 0.415)),
    )

    def first_types(self) -> tuple[str, ...]:
        """第一个岔路口上，第 1 层两个节点的属性，从左到右，没读到的是空字符串。"""
        return tuple(type_id for type_id, _ in map(self._label, self.FIRST_ICONS))

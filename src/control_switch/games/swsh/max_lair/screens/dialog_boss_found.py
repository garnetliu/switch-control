"""DialogBossFound：镜头停在首领上。"""

from control_switch.games.swsh.screens import DialogBlackNarrow
from control_switch.types import Rect

from .type_icons import TypeIcons


class DialogBossFound(DialogBlackNarrow, TypeIcons):
    """路线图下面的黑色对话框写着「从巢穴深处发现了／×属性宝可梦的强烈反应！」，这时镜头不动。"""

    description = "发现首领"
    TEXTS = ("从巢穴深处发现了",)
    # 首领的属性图标，三种路线图的位置都在里面
    BOSS_ICON: Rect = ((0.485, 0.31), (0.531, 0.385))

    def boss_type(self) -> str:
        """首领的属性，没读到是空字符串。"""
        return self._label(self.BOSS_ICON)[0]

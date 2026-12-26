"""DialogBlackAll：画面下方占满左右的黑色对话框。"""

from control_switch.types import Rect

from .dialog import Dialog


class DialogBlackAll(Dialog):
    """战斗里的文字用的黑色对话框，从画面最左边到最右边。"""

    description = "占满左右的黑色对话框"
    TOP_LINE: Rect = ((0.0, 574 / 720), (1.0, 576 / 720))
    BOTTOM_LINE: Rect = ((0.0, 698 / 720), (1.0, 700 / 720))
    # 这种对话框 0.43 以上，别的对话框最高 0.28
    MIN_BOTTOM = 0.4
    TEXT_AREAS = (
        ((0.087, 0.815), (0.586, 0.884)),
        ((0.087, 0.888), (0.586, 0.958)),
    )

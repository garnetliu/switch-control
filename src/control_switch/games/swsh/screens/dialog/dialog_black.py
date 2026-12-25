"""DialogBlack：画面下方中间的黑色对话框。"""

from control_switch.types import Rect

from .dialog import Dialog


class DialogBlack(Dialog):
    """系统的话用的黑色对话框，例如「要保存目前为止的冒险记录吗？」。"""

    description = "黑色对话框"
    TOP_LINE: Rect = ((220 / 1280, 574 / 720), (1060 / 1280, 576 / 720))
    BOTTOM_LINE: Rect = ((220 / 1280, 701 / 720), (1060 / 1280, 703 / 720))
    # 这种对话框 0.95 以上；DialogBlackAll 的下边只高 3 个像素，在这里最高 0.66
    MIN_BOTTOM = 0.8
    TEXT_AREAS = (((260 / 1280, 590 / 720), (700 / 1280, 632 / 720)),)

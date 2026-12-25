"""DialogBlackNarrow：画面下方中间、窄一些的黑色对话框。"""

from control_switch.types import Rect

from .dialog import Dialog


class DialogBlackNarrow(Dialog):
    """比 DialogBlack 窄、矮，字小一些，例如「要走哪条路？」。"""

    description = "窄的黑色对话框"
    TOP_LINE: Rect = ((320 / 1280, 574 / 720), (960 / 1280, 576 / 720))
    BOTTOM_LINE: Rect = ((320 / 1280, 675 / 720), (960 / 1280, 677 / 720))
    # 这种对话框 0.74 以上，别的对话框最高 0.24
    MIN_BOTTOM = 0.5
    TEXT_AREAS = (((345 / 1280, 585 / 720), (930 / 1280, 627 / 720)),)

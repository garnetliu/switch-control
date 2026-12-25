"""DialogWhite：画面下方的白色对话框。"""

from control_switch.types import Hsv, Rect

from ..dialog import Dialog


class DialogWhite(Dialog):
    """别人说话时画面下方的白色对话框，两头是半圆，轮廓线只取中间直的那一段。"""

    description = "白色对话框"
    # 白色的亮度在 251 以上，还半透明的到 247
    BACKGROUND: tuple[Hsv, Hsv] = ((0, 0, 250), (180, 30, 255))
    TOP_LINE: Rect = ((283 / 1280, 574 / 720), (997 / 1280, 576 / 720))
    BOTTOM_LINE: Rect = ((283 / 1280, 699 / 720), (997 / 1280, 702 / 720))
    MIN_TOP = 0.8
    MIN_BOTTOM = 0.8

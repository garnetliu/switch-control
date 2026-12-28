"""DialogBlack：画面下方中间的黑色对话框。"""

from control_switch.types import Rect

from .dialog import Dialog


class DialogBlack(Dialog):
    """系统的话用的黑色对话框，例如「要保存目前为止的冒险记录吗？」。"""

    description = "黑色对话框"
    TOP_LINE: Rect = ((220 / 1280, 574 / 720), (1060 / 1280, 576 / 720))
    # 和 DialogBlackAll 一样看斜线，不看下边的轮廓线：两种对话框的下边只差 3 个像素，斜线的位置差得远
    SLANTS = (
        ((275 / 1280, 586 / 720), (225 / 1280, 692 / 720)),
        ((999 / 1280, 586 / 720), (949 / 1280, 692 / 720)),
    )
    TEXT_AREAS = (((260 / 1280, 590 / 720), (700 / 1280, 632 / 720)),)

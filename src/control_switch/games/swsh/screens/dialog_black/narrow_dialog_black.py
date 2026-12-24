"""NarrowDialogBlack：窄一些的黑色对话框。"""

from control_switch.types import Rect

from .dialog_black import DialogBlack


class NarrowDialogBlack(DialogBlack):
    """和 DialogBlack 一样，只是对话框窄一些，第一行字的位置不同。"""

    FIRST_LINE: Rect = ((345 / 1280, 585 / 720), (930 / 1280, 627 / 720))

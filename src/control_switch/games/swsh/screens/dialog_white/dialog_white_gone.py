"""DialogWhiteGone：白色对话框关掉了。"""

from control_switch.clients import Screenshot

from .dialog_white import DialogWhite


class DialogWhiteGone(DialogWhite):
    """画面下方没有白色对话框。"""

    description = "白色对话框关掉了"

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)

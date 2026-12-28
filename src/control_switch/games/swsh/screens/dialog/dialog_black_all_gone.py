"""DialogBlackAllGone：占满左右的黑色对话框关掉了。"""

from control_switch.clients import Screenshot

from .dialog_black_all import DialogBlackAll


class DialogBlackAllGone(DialogBlackAll):
    """画面下方没有占满左右的黑色对话框。"""

    description = "占满左右的黑色对话框关掉了"

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)

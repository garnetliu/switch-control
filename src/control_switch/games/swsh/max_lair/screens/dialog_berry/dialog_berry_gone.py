"""DialogBerryGone：树果的对话框关掉了。"""

from control_switch.clients import Screenshot

from .dialog_berry import DialogBerry


class DialogBerryGone(DialogBerry):
    """画面上没有树果的对话框。"""

    description = "树果的对话框关掉了"

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)

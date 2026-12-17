"""DialogGone：对话框关掉了。"""

from control_switch.clients import Screenshot

from .dialog import Dialog


class DialogGone(Dialog):
    """画面下方没有对话框。"""

    description = "对话框关掉了"
    timeout = 10.0
    interval = 1.5

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)

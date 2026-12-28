"""DialogText：说着某句话的对话框。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .dialog import Dialog


class DialogText(Dialog):
    """对话框的 LINE 这一行读出来对得上 TEXTS 里的一个。子类写 LINE、TEXTS 和说明。"""

    LINE: Rect
    TEXTS: tuple[str, ...]

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._says(screenshot, self.LINE, self.TEXTS)

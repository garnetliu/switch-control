"""DialogBlack：画面下方中间的黑色对话框，里面写着某句话。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class DialogBlack(Screen):
    """系统的话用的黑色对话框，第一行是 TEXT。只看字：别的地方同一个位置没有这句话。"""

    # 第一行字，正好一行
    FIRST_LINE: Rect = ((260 / 1280, 590 / 720), (700 / 1280, 632 / 720))
    # 第一行写着什么
    TEXT: str

    def _check(self, screenshot: Screenshot) -> bool:
        text = screenshot.read_text(self.FIRST_LINE, label=self.description)
        return self._match_text(text, (self.TEXT,)) is not None

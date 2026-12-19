"""Box：盒子画面，读当前盒子的编号。"""

import re
import unicodedata

from control_switch.clients import Screenshot
from control_switch.screens import ValueScreen
from control_switch.types import Rect


class Box(ValueScreen[int]):
    """盒子画面：盒子名那里读得出「盒子 N」，value 是 N。

    打开盒子时画面先半透明地闪一下、黑屏，才真正出来，半透明时也读得出编号，所以要连着几张一样。
    """

    description = "盒子画面"
    # 按 L、R 换盒子之后多看一会儿再补按：盒子名换完要一段动画，补按早了会多换一个
    interval = 1.0
    TITLE: Rect = ((0.34, 0.11), (0.56, 0.165))

    def _read(self, screenshot: Screenshot) -> int | None:
        text = unicodedata.normalize("NFKC", screenshot.read_text(self.TITLE, label="盒子编号"))
        match = re.search(r"盒子\s*(\d+)", text)
        return int(match.group(1)) if match else None

"""InternetMenu：连接互联网的菜单，游戏里叫 Y 通信。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class InternetMenu(Screen):
    """按 Y 打开的 Y 通信，顶上一条是深蓝色的。上面盖着系统的弹窗、变暗了也算。"""

    description = "Y 通信"
    BAR: Rect = ((0.05, 0.01), (0.75, 0.055))
    # Y 通信 0.64 以上，别的画面不到 0.1
    MIN_BLUE = 0.4
    # 右上角写着现在用什么连接
    CONNECTION: Rect = ((0.87, 0.01), (0.95, 0.06))
    LOCAL_TEXT = "本地"
    # 打开、关掉要一会儿，太快补按会多按一次
    interval = 2.0

    def is_local(self) -> bool:
        """现在用的是本地连接，没有连接互联网。"""
        text = self.screenshot.read_text(self.CONNECTION, label="用什么连接")
        return self._match_text(text, (self.LOCAL_TEXT,)) is not None

    def _check(self, screenshot: Screenshot) -> bool:
        blue = screenshot.color_ratio(
            self.BAR, (110, 150, 40), (128, 255, 255), label=self.description
        )
        return blue >= self.MIN_BLUE

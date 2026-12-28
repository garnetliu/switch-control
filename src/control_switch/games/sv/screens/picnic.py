"""Picnic：野餐，可以走动。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect

from .dialog import Dialog


class Picnic(Screen):
    """野餐：左下角按键提示的最后一行写着「结束野餐」，并且没有对话框（「要结束野餐吗？」）。

    提示的底是半透明的，背景从沙滩换成水面时和截下来的图比不上，所以读字。
    开野餐时这一行约 1.4 秒就出来，桌子要 5.6 秒，宝可梦 7 到 9 秒。
    """

    description = "野餐"
    # 「结束野餐」四个字
    END_PICNIC: Rect = ((80 / 1280, 662 / 720), (158 / 1280, 692 / 720))
    # 左下角的提示：这个位置会出现的字，遇到新的直接加进来
    END_PICNIC_TEXTS = ("结束野餐",)
    # 主菜单选野餐按 A 之后要 1.4 到 3.4 秒才出来；做完三明治的结果画面按 A 之后约 1.6 秒，
    # 多按一下会打开桌子的菜单。确认框按 B 关掉马上就是
    interval = 5.0

    def _check(self, screenshot: Screenshot) -> bool:
        return self._match_text(
            screenshot.read_text(self.END_PICNIC, label="结束野餐的提示"), self.END_PICNIC_TEXTS
        ) is not None and not Dialog().matches(screenshot)

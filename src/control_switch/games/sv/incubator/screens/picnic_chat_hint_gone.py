"""PicnicChatHintGone：野餐时面前没有宝可梦挡着。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class PicnicChatHintGone(Screen):
    """左边没有 A 按钮的提示（「聊天」）：面前有宝可梦挡着时才有。A 按钮那一块白色像素占比不超过 WHITE_MAX。
    等宝可梦让开最多 timeout 秒，超时就吹口哨再等。"""

    description = "面前没有宝可梦挡着"
    timeout = 30.0
    A_BUTTON: Rect = ((0.020, 0.590), (0.055, 0.650))
    WHITE_MAX = 0.05

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            screenshot.color_ratio(self.A_BUTTON, (0, 0, 200), (180, 40, 255), label="A 键提示")
            <= self.WHITE_MAX
        )

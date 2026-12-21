"""UserPicker：选用户的界面。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .screen import Screen


class UserPicker(Screen):
    """选用户的界面：标题是「由谁来游玩软件」。"""

    # 这个画面是什么：超时的报错和存图时检查过的区域旁边写的说明
    description = "选用户的界面"
    # 关掉软件后等选用户的界面最多几秒
    timeout = 30.0
    # 界面的标题
    TITLE: Rect = ((0.0, 0.45), (0.5, 0.55))
    # 标题：这个位置会出现的字，遇到新的直接加进来
    TITLE_TEXTS = ("由谁来游玩软件",)

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            self._match_text(
                screenshot.read_text(self.TITLE, label=self.description), self.TITLE_TEXTS
            )
            is not None
        )

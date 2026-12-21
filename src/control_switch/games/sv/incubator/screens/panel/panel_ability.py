"""PanelAbility：面板的特性页。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .panel import Panel


class PanelAbility(Panel):
    """按加号切出的特性页：中间那一行的标签是「特性」。能读特性和种类名。蛋没有这一页。"""

    description = "面板的特性页"
    # 按加号换页有一小段动画，隔 1 秒才补按，不然会多换一页
    interval = 1.0
    ABILITY: Rect = ((0.76, 0.53), (0.95, 0.585))

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            super()._check(screenshot)
            and self._match_text(self._label(screenshot), self.LABEL_TEXTS) == "特性"
        )

    def ability(self) -> str:
        """特性，读不出来抛 ScreenMismatchError。"""
        ability = self.screenshot.read_text(self.ABILITY, label="特性")
        if not ability:
            raise self._unreadable("特性")
        return ability

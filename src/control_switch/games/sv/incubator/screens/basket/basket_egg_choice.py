"""BasketEggChoice：问要不要领走蛋。"""

from control_switch.clients import Screenshot
from control_switch.games.sv.screens import DialogPrompt


class BasketEggChoice(DialogPrompt):
    """「有宝可梦的蛋！……要领走蛋吗？」下面出了「是 / 否」选择框，箭头默认在「是」。

    字先出，再按一下 A 才出选择框；只有字的那一页不算。
    """

    description = "问要不要领走蛋"
    LINE = DialogPrompt.SECOND_LINE
    TEXTS = ("要领走蛋吗",)
    # 按 A 后过了 interval 秒还没出选择框就再按。实测按 A 后 0.31～0.34 秒出选择框，
    # 间隔要比它长，不然选择框刚出来又按一下就选了「是」
    interval = 0.4
    # 实测按上、下后 0.18～0.21 秒箭头换到另一项
    move_interval = 0.4

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._says(screenshot, self.LINE, self.TEXTS)

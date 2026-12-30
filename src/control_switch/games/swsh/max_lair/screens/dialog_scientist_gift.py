"""DialogScientistGift：路上的研究员说把哪只换给谁。"""

import re

from control_switch.clients import TextMatcher
from control_switch.games.swsh.screens import DialogWhite

from ..clients import PokemonData


class DialogScientistGift(DialogWhite):
    """「这次，我就把大舌头 / 租给俊博吧！」。没有人换时说的是「没人希望交换啊。」，不算。"""

    description = "研究员换给谁"
    TEXT_AREAS = (
        ((262 / 1280, 585 / 720), (1020 / 1280, 638 / 720)),
        ((262 / 1280, 638 / 720), (1020 / 1280, 690 / 720)),
    )
    TEXTS = ("我就把",)
    # 第一行名字前面的话，每次都一样
    BEFORE_NAME = "这次，我就把"

    def pokemon(self, data: PokemonData) -> str:
        """换的是哪只，中文名，不带样子。认不出抛 ScreenMismatchError。

        拿整行比，不在这一行里找名字：那样名字前后可以有别的字，两个字的名字只对上一个字也算。
        """
        lines = tuple(f"{self.BEFORE_NAME}{name}" for name in data.rental_card_names)
        line = self.screenshot.read_choice(self.TEXT_AREAS[0], lines, label=self.description)
        if line is None:
            raise self._unreadable(f"换的是哪只宝可梦，读到的是「{self._line_text(0)}」")
        return line.removeprefix(self.BEFORE_NAME)

    def trainer(self) -> str:
        """换给谁，训练家的名字，原样返回，可能有读错的字。"""
        text = self._line_text(1)
        return re.sub(r"^.*?给|吧$", "", text)

    def _line_text(self, line: int) -> str:
        """第几行字，从 0 开始。"""
        text = self.screenshot.read_text(self.TEXT_AREAS[line], label=self.description)
        return TextMatcher.normalize(text)

"""PanelNature：面板的性格页。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from ...types import Judgement
from .panel import Panel


class PanelNature(Panel):
    """按加号切出的性格页（评定）：中间那一行的标签是「性格」。能读六项判定词、性格和种类名。蛋没有这一页。"""

    description = "面板的性格页"
    # 按加号换页有一小段动画，隔 1 秒才补按，不然会多换一页
    interval = 1.0
    NATURE: Rect = ((0.755, 0.535), (0.86, 0.58))
    # 六项判定词的位置：HP、攻击、防御、速度、特防、特攻（顺时针）
    JUDGEMENTS: tuple[Rect, ...] = (
        ((0.82, 0.195), (0.90, 0.24)),
        ((0.885, 0.305), (0.96, 0.35)),
        ((0.885, 0.405), (0.96, 0.45)),
        ((0.82, 0.47), (0.90, 0.515)),
        ((0.70, 0.405), (0.78, 0.45)),
        ((0.70, 0.305), (0.78, 0.35)),
    )
    # JUDGEMENTS 里第几个依次是 HP、攻击、防御、特攻、特防、速度
    ORDER = (0, 1, 2, 5, 4, 3)

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            super()._check(screenshot)
            and self._match_text(self._label(screenshot), self.LABEL_TEXTS) == "性格"
        )

    def nature(self) -> str:
        """「性格」右边那一格的字，读不出来抛 ScreenMismatchError。"""
        nature = self.screenshot.read_text(self.NATURE, label="性格")
        if not nature:
            raise self._unreadable("性格")
        return nature

    def judgements(self) -> tuple[Judgement, ...]:
        """六项的判定词，顺序和 iv_target 一样：HP、攻击、防御、特攻、特防、速度。
        有一项对不上判定词抛 ScreenMismatchError。"""
        words: list[Judgement] = []
        for index in self.ORDER:
            text = self.screenshot.read_text(self.JUDGEMENTS[index], label=f"判定词{index}")
            word = self._match_text(text, Judgement)
            if word is None:
                raise self._unreadable(f"第 {index} 个判定词")
            words.append(word)
        return tuple(words)

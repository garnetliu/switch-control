"""PanelJudgements：盒子画面右边面板评定页上六项的判定词。"""

from control_switch.clients import Screenshot
from control_switch.screens import ValueScreen
from control_switch.types import Rect

from ...config import IncubatorConfig


class PanelJudgements(ValueScreen[tuple[str, ...]]):
    """value 是六项的判定词，顺序和 iv_target 一样：HP、攻击、防御、特攻、特防、速度。面板要在评定页。"""

    description = "面板的六项判定词"
    # 面板上六项的位置：HP、攻击、防御、速度、特防、特攻（顺时针）
    AREAS: tuple[Rect, ...] = (
        ((0.82, 0.195), (0.90, 0.24)),
        ((0.885, 0.305), (0.96, 0.35)),
        ((0.885, 0.405), (0.96, 0.45)),
        ((0.82, 0.47), (0.90, 0.515)),
        ((0.70, 0.405), (0.78, 0.45)),
        ((0.70, 0.305), (0.78, 0.35)),
    )
    # AREAS 里第几个依次是 HP、攻击、防御、特攻、特防、速度
    ORDER = (0, 1, 2, 5, 4, 3)

    def _read(self, screenshot: Screenshot) -> tuple[str, ...] | None:
        """六项都读到判定词才算，有一项不是返回 None。"""
        words: list[str] = []
        for index in self.ORDER:
            text = screenshot.read_text(self.AREAS[index], label=f"判定词{index}")
            word = next((word for word in IncubatorConfig.judgements if word in text), None)
            if word is None:
                return None
            words.append(word)
        return tuple(words)

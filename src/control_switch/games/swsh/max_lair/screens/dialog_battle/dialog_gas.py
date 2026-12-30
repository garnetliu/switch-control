"""DialogGas：有化学变化气体特性的宝可梦上场了。"""

from .dialog_battle_text import DialogBattleText


class DialogGas(DialogBattleText):
    """写着「周围充满了化学变化气体！」，读错一个字也算。"""

    description = "「周围充满了化学变化气体！」"
    TEXT = "周围充满了化学变化气"

    def _is_wanted(self, text: str) -> bool:
        return self._match_text(text, (self.TEXT,)) is not None

"""DialogBattleText：战斗里的一句话。"""

from control_switch.clients import Screenshot

from .dialog_battle import DialogBattle


class DialogBattleText(DialogBattle):
    """战斗里占满左右的黑色对话框，写着新的一句话。只用来把话写进日志，

    打赢、倒下、天气这些要做事的话各有自己的画面类，不看这里读到的。
    字是一个一个出来的，这里读到的可能是只出来一半的。
    """

    description = "战斗里的一句话"

    def __init__(self, last: str = ""):
        """last 是上一句，用 text 读的；还是这一句的不算。"""
        self._last = last

    def _texts_match(self, screenshot: Screenshot) -> bool:
        """有字，并且不是上一句。对话框刚出来时有一会儿没有字。"""
        text = self._read(screenshot)
        return bool(text) and not self._is_last(text)

    def _is_last(self, text: str) -> bool:
        """text 是不是上一句，读错一个字也算。两边都比：只读出第一行的，和读全了的不是同一句。"""
        return (
            self._match_text(text, (self._last,)) is not None
            and self._match_text(self._last, (text,)) is not None
        )

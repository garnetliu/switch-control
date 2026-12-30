"""DialogBattleText：战斗里的一句话。"""

from control_switch.clients import Screenshot

from .dialog_battle import DialogBattle


class DialogBattleText(DialogBattle):
    """战斗里占满左右的黑色对话框，写着新的一句话，还是上一句的不算。

    直接用它只是把话写进日志。倒下、气体、天气、场地要做事，各有一个类继承它，只多写自己认的字。
    字是一个一个出来的，这里读到的可能是只出来一半的。和上一句只差一个字会当成同一句，
    所以子类认的字不能带句子的最后一个字：少最后一个字的先当成上一句，出全的就认不出来了。
    """

    description = "战斗里的一句话"

    def __init__(self, last: str = ""):
        """last 是上一句，用 text 读的；还是这一句的不算。"""
        self._last = last

    def _texts_match(self, screenshot: Screenshot) -> bool:
        """有字，不是上一句，并且是这个类要认的。对话框刚出来时有一会儿没有字。"""
        text = self._read(screenshot)
        return bool(text) and not self._is_last(text) and self._is_wanted(text)

    def _is_wanted(self, text: str) -> bool:
        """text 是不是这个类要认的话，这里什么话都算。"""
        return True

    def _is_last(self, text: str) -> bool:
        """text 是不是上一句，读错一个字也算。两边都比：只读出第一行的，和读全了的不是同一句。"""
        return (
            self._match_text(text, (self._last,)) is not None
            and self._match_text(self._last, (text,)) is not None
        )

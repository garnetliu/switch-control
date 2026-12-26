"""DialogBattle：战斗里的文字。"""

from control_switch.clients import TextMatcher
from control_switch.games.swsh.screens import DialogBlackAll


class DialogBattle(DialogBlackAll):
    """战斗里占满左右的黑色对话框，要写着 TEXTS 里的字。"""

    description = "战斗里的文字"

    def _text_matches(self, text: str, target: str) -> bool:
        """要一字不差：「使出了」和「出现了」只差一个字。"""
        return target in TextMatcher.normalize(text)

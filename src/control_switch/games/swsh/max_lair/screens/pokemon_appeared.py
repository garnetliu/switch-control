"""PokemonAppeared：战斗开始时的「×××出现了！」。"""

from control_switch.clients import TextMatcher
from control_switch.games.swsh.screens import DialogBlackAll


class PokemonAppeared(DialogBlackAll):
    """一场战斗开始，占满左右的黑色对话框里写着「×××出现了！」。"""

    description = "「×××出现了！」"
    TEXTS = ("出现了",)
    # 从抓完第三只到首领出现，旧日志里最长 80 秒；中间的画面不按的话还要等倒计时
    timeout = 180.0
    interval = 1.0

    def _text_matches(self, text: str, target: str) -> bool:
        """要一字不差：战斗里的「使出了」只差一个字。"""
        return target in TextMatcher.normalize(text)

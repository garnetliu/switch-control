"""PokemonAppeared：战斗开始时的「×××出现了！」。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogBlackAll


class PokemonAppeared(DialogBlackAll):
    """一场战斗开始，占满左右的黑色对话框里写着「×××出现了！」。"""

    description = "「×××出现了！」"
    # 要一字不差：战斗里的「使出了」只差一个字
    TEXT = "出现了"
    # 从抓完第三只到首领出现，旧日志里最长 80 秒；中间的画面不按的话还要等倒计时
    timeout = 180.0
    interval = 1.0

    def _check(self, screenshot: Screenshot) -> bool:
        if not super()._check(screenshot):
            return False
        text = screenshot.read_text(self.FIRST_LINE, label=self.description)
        return self.TEXT in self._normalize(text)

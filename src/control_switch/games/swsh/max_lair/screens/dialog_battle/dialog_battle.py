"""DialogBattle：战斗里的文字。"""

from control_switch.clients import Screenshot, TextMatcher
from control_switch.games.swsh.screens import DialogBlackAll


class DialogBattle(DialogBlackAll):
    """战斗里占满左右的黑色对话框，要写着 TEXTS 里的字。"""

    description = "战斗里的文字"

    def _text_matches(self, text: str, target: str) -> bool:
        """要一字不差：「使出了」和「出现了」只差一个字。"""
        return target in TextMatcher.normalize(text)

    def text(self) -> str:
        """写着的话，两行中间用「 / 」隔开，例如「凛香的直冲熊使出了 / 十字劈！」。"""
        return self._read(self.screenshot)

    def _read(self, screenshot: Screenshot) -> str:
        """写着的话，两行中间用「 / 」隔开，例如「凛香的直冲熊使出了 / 十字劈！」。"""
        lines = (screenshot.read_text(area, label=self.description) for area in self.TEXT_AREAS)
        return " / ".join("".join(line.split()) for line in lines if line.strip())

"""DialogWeatherOff：有无关天气、气闸特性的宝可梦上场了。"""

from .dialog_battle_text import DialogBattleText


class DialogWeatherOff(DialogBattleText):
    """写着「天气的影响消失了！」。天气还在，只是没有效果，所以和 DialogWeather 分开。"""

    description = "「天气的影响消失了！」"
    TEXT = "天气的影响消失"

    def _is_wanted(self, text: str) -> bool:
        return self._match_text(text, (self.TEXT,)) is not None

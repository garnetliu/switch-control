"""DialogWin：打赢了。"""

from control_switch.clients import Screenshot

from .dialog_battle import DialogBattle


class DialogWin(DialogBattle):
    """「多边兽变得虚弱了！ / 现在是使用精灵球的好机会！」，看第二行，读错一个字也算。

    字是一个一个出来的，第二行出得差不多了才对得上，连续两张都对上才算。
    这句话一直停到选了捕捉不捕捉，等得到两张。
    """

    description = "打赢了"
    stable_count = 2
    # Battle 里排在第一个，等多久按它算：从出完招等到下一句，要等四个人都选好。
    # 打赢没认出来时会停在「捕捉 / 不捕捉」上，真机上 50 秒后游戏自己选不捕捉，不能等到那时候
    timeout = 50.0
    TEXT = "现在是使用精灵球的好机会"

    def _texts_match(self, screenshot: Screenshot) -> bool:
        found = screenshot.read_choice(
            self.TEXT_AREAS[1], (self.TEXT,), label=self.description, part=True
        )
        return found is not None

"""DialogBlackAllGone：占满左右的黑色对话框关掉了。"""

from control_switch.clients import Screenshot

from .dialog_black_all import DialogBlackAll


class DialogBlackAllGone(DialogBlackAll):
    """画面下方没有占满左右的黑色对话框。"""

    description = "占满左右的黑色对话框关掉了"
    # 对话框还在时，可能有一张没认出来，连续几张都没有才算关掉了
    stable_count = 3

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)

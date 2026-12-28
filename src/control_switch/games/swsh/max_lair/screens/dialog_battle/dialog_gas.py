"""DialogGas：有化学变化气体特性的宝可梦上场了。"""

from control_switch.clients import Screenshot

from .dialog_battle import DialogBattle


class DialogGas(DialogBattle):
    """第一行写着「周围充满了化学变化气体！」，读错一个字也算。"""

    description = "「周围充满了化学变化气体！」"
    TEXT = "周围充满了化学变化气体"

    def _texts_match(self, screenshot: Screenshot) -> bool:
        found = screenshot.read_choice(
            self.TEXT_AREAS[0], (self.TEXT,), label=self.description, part=True
        )
        return found is not None

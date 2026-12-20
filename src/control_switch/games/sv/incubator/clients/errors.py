"""孵蛋脚本自己的错误类型。"""


class BasketNotFoundError(RuntimeError):
    """和篮子说话时连着 MAX_QUIET 次都没有对话框；collected 是到这时一共收到的蛋数。"""

    def __init__(self, collected: int):
        super().__init__("连着几次都没有对话框，找不到篮子，请确认游戏设置里「镜头辅助」是开的")
        self.collected = collected

"""ValueScreen：从截图上读一个值的画面。"""

from abc import abstractmethod

from control_switch.clients import Screenshot

from .screen import Screen


class ValueScreen[T](Screen):
    """每张图读一个值（盒子编号、光标位置、种类名），连着 SAME_FRAMES 张读到一样的才算等到，读到的值放在 value。

    读不出来（_read 返回 None）就重新数。画面刚换、动画没放完时读到的值会变，只看一张会读早了。
    """

    # 要连着几张读到一样的值
    SAME_FRAMES = 3

    def __init__(self):
        super().__init__()
        # 等到之后读到的值；没等到是 None
        self.value: T | None = None
        # 正在数的值和已经连着读到几张
        self._candidate: T | None = None
        self._count = 0

    @abstractmethod
    def _read(self, screenshot: Screenshot) -> T | None:
        """从这一张图读值，读不出来返回 None。"""

    def _check(self, screenshot: Screenshot) -> bool:
        value = self._read(screenshot)
        if value is None:
            self._candidate, self._count = None, 0
            return False
        if value == self._candidate:
            self._count += 1
        else:
            self._candidate, self._count = value, 1
        if self._count < self.SAME_FRAMES:
            return False
        self.value = value
        return True

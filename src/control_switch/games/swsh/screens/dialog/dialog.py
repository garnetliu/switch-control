"""Dialog：对话框的基类。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Hsv, Line, Rect


class Dialog(Screen):
    """画面下方的对话框：中间是不透明的底色，上边有一条轮廓线；下边的轮廓线、对话框里的斜线，子类写了哪种就看哪种。

    黑色对话框的底色是深灰色，别的颜色由子类写。
    几种对话框宽、高不一样，轮廓线、斜线和读字的范围由子类写。正在淡入淡出、还半透明的不算。
    写了 TEXTS 的，还要读出来的字对得上。
    """

    # 几种对话框中间都是这一块
    MIDDLE: Rect = ((480 / 1280, 580 / 720), (800 / 1280, 672 / 720))
    # 底色的 HSV 范围。深灰色在 720p 截图上是 (51, 51, 51)，1080p 上是 47 或者 36
    BACKGROUND: tuple[Hsv, Hsv] = ((0, 0, 30), (180, 25, 58))
    # 底色至少占多少，剩下的是字
    MIN_BACKGROUND = 0.5

    # 上边的轮廓线，左右是对话框的宽，上下各留 1 个像素
    TOP_LINE: Rect
    # 轮廓线至少有多长，占对话框的宽多少。对话框上面是深色时，上边只看得出一半
    MIN_TOP = 0.4
    # 下边的轮廓线和它至少有多长，没写 BOTTOM_LINE 的不看。
    # 靠对话框和它下面那一条画面的明暗差找，下面的画面和对话框一样亮时找不到，这种对话框改用 SLANTS
    BOTTOM_LINE: Rect | None = None
    MIN_BOTTOM: float
    # 对话框里的斜线：两头各有一块颜色深一点的斜块，这是它靠里的那条边；空的不看。
    # 对话框出现、消失的时候斜块在滑动，停稳了才在这个位置，所以正在出现、消失的不算
    SLANTS: tuple[Line, ...] = ()
    # 每一条斜线至少有多少行找得到
    MIN_SLANT = 0.8

    # 每一行字的范围，从上到下
    TEXT_AREAS: tuple[Rect, ...] = ()
    # 每一行要写着什么，和 TEXT_AREAS 从第一行开始一一对应；空的不看字
    TEXTS: tuple[str, ...] = ()

    def text(self) -> str:
        """写着的话，两行中间用「 / 」隔开，例如「凛香的直冲熊使出了 / 十字劈！」。"""
        return self._read(self.screenshot)

    def _read(self, screenshot: Screenshot) -> str:
        """写着的话，两行中间用「 / 」隔开，例如「凛香的直冲熊使出了 / 十字劈！」。"""
        lines = (screenshot.read_text(area, label=self.description) for area in self.TEXT_AREAS)
        return " / ".join("".join(line.split()) for line in lines if line.strip())

    def _check(self, screenshot: Screenshot) -> bool:
        return self._has_dialog(screenshot)

    def _has_dialog(self, screenshot: Screenshot) -> bool:
        """有这种对话框，写了 TEXTS 的字也对得上。"""
        background = screenshot.color_ratio(
            self.MIDDLE, *self.BACKGROUND, label=f"{self.description}的底色"
        )
        return (
            background >= self.MIN_BACKGROUND
            and self._line(screenshot, self.TOP_LINE) >= self.MIN_TOP
            and self._bottom_matches(screenshot)
            and self._slants_match(screenshot)
            and self._texts_match(screenshot)
        )

    def _bottom_matches(self, screenshot: Screenshot) -> bool:
        """写了 BOTTOM_LINE 的，下边的轮廓线要够长。"""
        if self.BOTTOM_LINE is None:
            return True
        return self._line(screenshot, self.BOTTOM_LINE) >= self.MIN_BOTTOM

    def _slants_match(self, screenshot: Screenshot) -> bool:
        """SLANTS 里每一条斜线都找得到。"""
        return all(
            screenshot.slanted_line_ratio(slant, label=f"{self.description}的斜线")
            >= self.MIN_SLANT
            for slant in self.SLANTS
        )

    def _line(self, screenshot: Screenshot, area: Rect) -> float:
        return screenshot.line_ratio(area, "horizontal", label=f"{self.description}的轮廓线")

    def _texts_match(self, screenshot: Screenshot) -> bool:
        """TEXT_AREAS 每一行读出来的字，都对得上 TEXTS 里的那一行。"""
        return all(
            self._text_matches(screenshot.read_text(area, label=self.description), text)
            for area, text in zip(self.TEXT_AREAS, self.TEXTS, strict=False)
        )

    def _text_matches(self, text: str, target: str) -> bool:
        """读出来的一行字 text 对不对得上 target，读错一个字也算。"""
        return self._match_text(text, (target,)) is not None

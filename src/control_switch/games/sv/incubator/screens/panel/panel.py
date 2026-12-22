"""Panel：盒子画面右边的面板。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect

from ...config import IncubatorConfig


class Panel(Screen):
    """光标在宝可梦或蛋上时，盒子画面右边出来的面板；光标在空格上时没有。三种模式、按加号切的几种显示都一样。

    认面板看四样：面板左边的竖线，顶上黄条的下沿，黄条是黄色的，黄条上名字区域里黑色字的占比够。
    精灵球每只不一样，不看。按加号切出的几页各是一个继承它的类。
    除了判断，还给流程读认出面板的那张图上的东西：名字、闪光，特性页和性格页共有的种类名。
    """

    description = "盒子右边的面板"
    # 面板左边和左边画面的分界：线在 x=1249～1250，从画面顶到面板底（1920×1080 上）；
    # 两边各多取 3 个像素，缩到 1280×720 时线在 x=832～833，取整后还在区域中间
    LEFT_LINE: Rect = ((1246 / 1920, 0.0), (1255 / 1920, 1000 / 1080))
    # 黄条下沿和下面蒙层的分界：线在 y=79～80，720p 上在 y=52～53；同样上下各多取 3 个像素
    BAR_LINE: Rect = ((1270 / 1920, 76 / 1080), (1900 / 1920, 85 / 1080))
    # 两条线要连着的部分；有面板时是 1，没有时是 0
    LINE_MIN = 0.9
    BAR: Rect = ((0.70, 0.01), (0.99, 0.06))
    YELLOW_MIN = 0.5
    # 精灵球后面的名字
    NAME: Rect = ((0.70, 0.005), (0.86, 0.07))
    # 名字区域里黑色字的占比：一个字的「蛋」是 0.019，黄条上没字的地方是 0
    NAME_BLACK_MIN = 0.01
    # 闪光的星星：有图案（颜色的标准差超过 SPREAD_MIN）就是闪光
    STAR: Rect = ((0.878, 0.081), (0.906, 0.127))
    SPREAD_MIN = 80.0
    # 特性页、性格页第二行的种类名（「No.212 百变怪」里的「百变怪」）
    SPECIES: Rect = ((0.735, 0.08), (0.86, 0.125))
    # 特性页、性格页中间那一行左边的标签：特性页是「特性」，性格页是「性格」
    LABEL: Rect = ((0.655, 0.53), (0.74, 0.585))
    # 中间那一行的标签：这个位置会出现的字，遇到新的直接加进来
    LABEL_TEXTS = ("特性", "性格")

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            screenshot.line_ratio(self.LEFT_LINE, "vertical", label="面板左边的线") >= self.LINE_MIN
            and screenshot.line_ratio(self.BAR_LINE, "horizontal", label="黄条下沿的线")
            >= self.LINE_MIN
            and screenshot.color_ratio(self.BAR, (20, 150, 180), (35, 255, 255), label="面板的黄条")
            > self.YELLOW_MIN
            and screenshot.color_ratio(self.NAME, (0, 0, 0), (180, 255, 80), label="面板的名字")
            > self.NAME_BLACK_MIN
        )

    def name(self) -> str:
        """黄条上的名字。外国来的宝可梦是外文，种类名用 species。"""
        return self._name(self.screenshot)

    def shiny(self) -> bool:
        """是不是闪光。"""
        return self.screenshot.color_spread(self.STAR, label="闪光星星") > self.SPREAD_MIN

    def species(self) -> str:
        """种类名，一直是游戏的语言，从全部宝可梦的名字里挑最像的，OCR 读错字也能挑对；
        只有特性页、性格页上有，读不出来抛 ScreenMismatchError。"""
        species = self.screenshot.read_choice(
            self.SPECIES, IncubatorConfig.pokemon_names, label="种类名"
        )
        if species is None:
            raise self._unreadable("种类名")
        return species

    def _name(self, screenshot: Screenshot) -> str:
        """screenshot 上黄条里的名字，读不出来是空字符串。"""
        return screenshot.read_text(self.NAME, label="面板的名字")

    def _label(self, screenshot: Screenshot) -> str:
        """中间那一行左边的标签，特性页、性格页用来认自己。"""
        return screenshot.read_text(self.LABEL, label="标签")

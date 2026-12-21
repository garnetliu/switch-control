"""Box：盒子画面。"""

import unicodedata
from functools import cache
from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.screens import Screen
from control_switch.types import Rect

from ...config import IncubatorConfig
from ...types import Cursor, Eggs


class Box(Screen):
    """盒子画面：最下面整条黄线，左上角的 X 图标和「整理」，右下角的 B 图标和「返回」都在。

    光标在哪、拿没拿着宝可梦、在哪个模式，这几样都不变（右下的「X 切换模式」会变，不看）。
    打开盒子时画面先半透明地闪一下、黑屏，才真正出来，所以要稳定一会才算。
    给流程读认出盒子画面的那张图上的东西：盒子名、光标位置、格子有没有宝可梦、蛋。
    相邻两格横向隔 0.0656、纵向隔 0.1167，队伍每一行和盒子每一行一样高。
    """

    description = "盒子画面"
    stable_for = 0.4
    # 按 L、R 换盒子之后多看一会儿再补按：盒子名换完要一段动画，补按早了会多换一个
    interval = 1.0
    # 最下面的黄线：y=1076～1079、整条宽（1920×1080 上），整条都是黄色
    LINE: Rect = ((0.0, 1076 / 1080), (1.0, 1.0))
    LINE_MIN = 0.9
    # 左上角的 X 图标和右下角的 B 图标：模板是圆形图标本身，圆外面透明不比；找的范围比图标每边宽 6 像素
    CLOSE_ICON = Template(Path(__file__).with_name("box_close_x.png"))
    CLOSE_AREA: Rect = ((17 / 1920, 13 / 1080), (61 / 1920, 57 / 1080))
    BACK_ICON = Template(Path(__file__).with_name("box_back_b.png"))
    BACK_AREA: Rect = ((1791 / 1920, 1017 / 1080), (1833 / 1920, 1059 / 1080))
    # 盒子画面上两个图标是 0.986～0.992，别的画面最高 0.932
    ICON_MIN_SCORE = 0.96
    # 左上角的「整理」、右下角的「返回」
    ORGANIZE: Rect = ((170 / 1920, 15 / 1080), (243 / 1920, 55 / 1080))
    # 左上角：这个位置会出现的字，遇到新的直接加进来
    ORGANIZE_TEXTS = ("整理",)
    BACK: Rect = ((1828 / 1920, 1018 / 1080), (1895 / 1920, 1058 / 1080))
    # 右下角：这个位置会出现的字，遇到新的直接加进来
    BACK_TEXTS = ("返回",)
    # 盒子名那一栏
    NAME: Rect = ((0.34, 0.11), (0.56, 0.165))
    # 光标是一个空心的倒三角箭头（从 1080p 截图上裁下来的缩成 720p），透明的地方不比
    ARROW = Template(Path(__file__).with_name("cursor_arrow.png"))
    # 光标所在的位置是 0.994～0.998，别的位置最高 0.909
    ARROW_MIN_SCORE = 0.96
    # 格子里有宝可梦或蛋：格子下半截（见 _slot）颜色的标准差。空格是一片纯色，光标停着变黄也是纯色，
    # 不超过 9；有宝可梦或蛋的至少 77
    SLOT_SPREAD_MIN = 30.0
    # 整只蛋（从 1080p 截图上裁下来的缩成 720p），背景透明不比；最下面超出格子范围的几行去掉了
    EGG = Template(Path(__file__).with_name("egg.png"))
    # 蛋 0.992 左右，光标停着变黄的蛋 0.986；宝可梦和空格最高 0.938
    EGG_MIN_SCORE = 0.96

    def _check(self, screenshot: Screenshot) -> bool:
        # 文字识别最慢，放最后
        return (
            screenshot.color_ratio(self.LINE, (20, 150, 180), (35, 255, 255), label="最下面的黄线")
            > self.LINE_MIN
            and screenshot.similarity(self.CLOSE_AREA, self.CLOSE_ICON, label="左上的 X 图标")
            > self.ICON_MIN_SCORE
            and screenshot.similarity(self.BACK_AREA, self.BACK_ICON, label="右下的 B 图标")
            > self.ICON_MIN_SCORE
            and self._match_text(
                screenshot.read_text(self.ORGANIZE, label="整理"), self.ORGANIZE_TEXTS
            )
            is not None
            and self._match_text(screenshot.read_text(self.BACK, label="返回"), self.BACK_TEXTS)
            is not None
        )

    def name(self) -> str:
        """盒子名，读不出抛 ScreenMismatchError。"""
        name = self._name(self.screenshot)
        if not name:
            raise self._unreadable("盒子名")
        return name

    def cursor(self) -> Cursor:
        """光标停在哪。拿起、放下、移动的动画中间箭头会消失，这时读不出来，抛 ScreenMismatchError。"""
        cursor = self._cursor(self.screenshot)
        if cursor is None:
            raise self._unreadable("光标")
        return cursor

    def occupied(self, cursor: Cursor) -> bool:
        """队伍或盒子的 cursor 那一格有没有宝可梦或蛋，光标停在那一格上也能看。"""
        spread = self.screenshot.color_spread(self._slot(cursor), label="格子有没有占")
        return spread > self.SLOT_SPREAD_MIN

    def occupied_slots(self) -> tuple[tuple[int, int], ...]:
        """盒子里有宝可梦或蛋的格子 (行, 列)，偶数行从左到右、奇数行从右到左，按这个顺序挨个走光标最少。"""
        occupied: list[tuple[int, int]] = []
        for row in range(IncubatorConfig.box_rows):
            columns = range(IncubatorConfig.box_columns)
            for col in columns if row % 2 == 0 else reversed(columns):
                if self.occupied(Cursor("slots", row, col)):
                    occupied.append((row, col))
        return tuple(occupied)

    def eggs(self) -> Eggs:
        """盒子里哪些格子是蛋、队伍里有几个蛋。光标停着的格子里的蛋会被压扁比不出来，光标要先移到格子外面。

        盒子和队伍的每一格（见 _slot）里找整只蛋的模板，超过 EGG_MIN_SCORE 的是蛋。
        """
        config = IncubatorConfig
        cells = [
            Cursor("slots", row, col)
            for row in range(config.box_rows)
            for col in range(config.box_columns)
        ] + [Cursor("party", row, 0) for row in range(config.party_rows)]
        eggs = [
            cell
            for cell in cells
            if self.screenshot.similarity(self._slot(cell), self.EGG, label="蛋")
            > self.EGG_MIN_SCORE
        ]
        slots = tuple((cell.row, cell.col) for cell in eggs if cell.place == "slots")
        return Eggs(slots, sum(cell.place == "party" for cell in eggs))

    def _name(self, screenshot: Screenshot) -> str:
        """screenshot 上的盒子名，全角字符换成半角、去掉空格，读不出是空字符串。"""
        text = unicodedata.normalize("NFKC", screenshot.read_text(self.NAME, label="盒子名"))
        return "".join(text.split())

    def _cursor(self, screenshot: Screenshot) -> Cursor | None:
        """screenshot 上光标在哪：每个能停的位置框里找箭头的模板，取最像并且超过 ARROW_MIN_SCORE 的，找不到是 None。"""
        best: tuple[float, Cursor] | None = None
        for cursor, rect in self._places():
            score = screenshot.similarity(rect, self.ARROW, label="盒子光标")
            if score >= self.ARROW_MIN_SCORE and (best is None or score > best[0]):
                best = (score, cursor)
        return None if best is None else best[1]

    @staticmethod
    def _slot(cursor: Cursor) -> Rect:
        """队伍或盒子 cursor 那一格的下半截，队伍和盒子一样大（1080p 上第 0 行、盒子第 0 列）：

        上边在箭头尖下面 y=256；下边 y=316，停在格子底边的边线上面（边线那两行颜色在变，下一行的箭头也会伸进来）；
        左右各比格子收 12 像素：盒子 x=462～558，队伍 x=274～370。往下一行加 126 像素，盒子往右一列加 126 像素。
        宝可梦和蛋的图案都在这里面；收窄之后光标停在下一行时弹出的名字标签伸不进来。
        """
        if cursor.place == "party":
            left = 274 / 1920
        elif cursor.place == "slots":
            left = (462 + 126 * cursor.col) / 1920
        else:
            raise ValueError(f"{cursor} 不是队伍或盒子的格子")
        down = 126 * cursor.row
        return ((left, (256 + down) / 1080), (left + 96 / 1920, (316 + down) / 1080))

    @staticmethod
    @cache
    def _places() -> tuple[tuple[Cursor, Rect], ...]:
        """每个光标能停的位置和找箭头的框：比箭头宽 6 像素、高 17 像素（1080p）。"""
        config = IncubatorConfig
        party = [
            (
                Cursor("party", row, 0),
                ((0.1445, 0.1685 + 0.1167 * row), (0.1872, 0.2435 + 0.1167 * row)),
            )
            for row in range(config.party_rows)
        ]
        slots = [
            (
                Cursor("slots", row, col),
                (
                    (0.2453 + 0.0656 * col, 0.1685 + 0.1167 * row),
                    (0.2880 + 0.0656 * col, 0.2435 + 0.1167 * row),
                ),
            )
            for row in range(config.box_rows)
            for col in range(config.box_columns)
        ]
        # 盒子名、「一览」、「搜寻」
        others = [
            (Cursor("other", 0, 0), ((0.4086, 0.0755), (0.4513, 0.1505))),
            (Cursor("other", 1, 0), ((0.3015, 0.7894), (0.3442, 0.8644))),
            (Cursor("other", 2, 0), ((0.5148, 0.7894), (0.5575, 0.8644))),
        ]
        return (*party, *slots, *others)

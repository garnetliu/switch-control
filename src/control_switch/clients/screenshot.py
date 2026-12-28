"""Screenshot：一张截图和它上面的检查。

区域用比例坐标 ((左, 上), (右, 下))，数值是占图片宽高的比例，和分辨率无关。
截图保持原始大小，不缩放，直接按比例裁剪。
要用像素数的地方（图标匹配、连通区域大小）都写成占画面高度的比例，用的时候再乘上这张图的高度。
颜色用 OpenCV 的 HSV：H 取 0 到 180，S、V 取 0 到 255。
"""

import time
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from control_switch.types import Circle, Hsv, Line, Mark, Picture, Point, Rect

from .template import Template
from .text_reader import TextReader


class Screenshot:
    """一张截图：什么时候截的、截图本身（BGR 数组），加上在它上面检查过的区域和各种检查。

    截图拿到什么就存什么：采集卡给的 BGR 数组原样存，botbase 给的 JPEG 解码一次再存。
    HSV、灰度用到时现算，不存（存一份 HSV 一张图多 8 MB）。
    几个画面判断同一张图时共用同一个对象，检查过的区域都记在它的 marks 里。
    """

    # 存图时给框写说明用的字体，按顺序找第一个有的；都没有就用 Pillow 自带的（中文会显示成方框）
    _LABEL_FONTS = (
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    )
    # 画框的颜色（RGB），区域多了轮流用
    _MARK_COLORS = ((255, 64, 64), (64, 200, 64), (64, 160, 255), (255, 200, 0), (220, 64, 220))
    # 取线条（Canny）的低、高门槛，压得低：两块颜色只差一点的交界也要取到
    _LINE_THRESHOLDS = (10, 30)
    # 找斜线时，线偏左、偏右多少以内都算在这条斜线上：720p 上 2 个像素，写成占画面高度的比例
    _SLANT_TOLERANCE = 2 / 720

    def __init__(self, picture: Picture, taken: float | None = None):
        """picture: 截图的 JPEG 或 PNG 字节，或者 BGR 数组（采集卡读到的帧）。字节解码失败抛 ValueError。

        taken: 截图的时间（time.time()），不给就是现在。
        """
        # Switch 的截图本身没有黑边，不去黑边：整屏很暗的画面（比如战败时黑屏上只有一条对话框）
        # 去黑边会把画面内容裁掉，按比例找的范围就全错位了
        self.bgr: np.ndarray = self._decode(picture) if isinstance(picture, bytes) else picture
        self.time = time.time() if taken is None else taken
        # 这张图上检查过的区域和检查的说明，出错存图时画出来
        self.marks: list[Mark] = []

    @staticmethod
    def _decode(data: bytes) -> np.ndarray:
        """解码成 BGR 数组。"""
        # 空字节 cv2.imdecode 会抛 cv2.error，不是 None
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
        if image is None:
            raise ValueError("无法解码图片")
        return image

    @classmethod
    def _label_font(cls, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        for path in cls._LABEL_FONTS:
            if Path(path).exists():
                return ImageFont.truetype(path, size)
        return ImageFont.load_default(size)

    def _mark(self, rect: Rect, label: str) -> None:
        """记下检查过的区域和检查的说明，每个检查的方法都会调。

        label 写这次检查在判断什么，出错存图时写在框旁边。同一个区域、同一个说明只记一次。
        """
        mark = Mark(rect, label)
        if mark not in self.marks:
            self.marks.append(mark)

    def _area(self, rect: Rect, label: str) -> np.ndarray:
        """按比例裁剪这张图，并记下这个区域和检查的说明。"""
        self._mark(rect, label)
        h, w = self.bgr.shape[:2]
        (left, top), (right, bottom) = rect
        return self.bgr[round(top * h) : round(bottom * h), round(left * w) : round(right * w)]

    # ---- 文字 ----

    def read_text(self, rect: Rect, *, label: str) -> str:
        """识别区域内的一行文字，没有文字返回空字符串，空的区域也能直接用来判断「有没有字」。

        区域里要正好是一行字（见 TextReader）。
        """
        return TextReader.shared().read(self._area(rect, label))

    def read_choice(
        self, rect: Rect, choices: Sequence[str], *, label: str, part: bool = False
    ) -> str | None:
        """区域内的一行字是 choices 里的哪一项，读错一个字也能挑对；哪一项都对不上、
        或者读不出字时返回 None（见 TextReader.choose）。
        part 为真时看这一行里有没有 choices 里的哪一段，前面、后面可以有别的字。"""
        return TextReader.shared().choose(self._area(rect, label), choices, part=part)

    # ---- 颜色 ----

    def color_ratio(self, rect: Rect, lower: Hsv, upper: Hsv, *, label: str) -> float:
        """区域内 HSV 在 lower 到 upper 之间的像素占比，0 到 1。"""
        hsv = cv2.cvtColor(self._area(rect, label), cv2.COLOR_BGR2HSV)
        return float(cv2.inRange(hsv, lower, upper).mean()) / 255

    def color_spread(self, rect: Rect, *, label: str) -> float:
        """区域内 B、G、R 三个通道各自的标准差加起来：一片纯色接近 0，有图案就大。"""
        return float(np.std(self._area(rect, label), axis=(0, 1)).sum())

    def brightness_std(self, rect: Rect, *, label: str) -> float:
        """区域内亮度（HSV 的 V，也就是 B、G、R 里最大的那个）的标准差：一片同样亮的接近 0。"""
        return float(self._area(rect, label).max(axis=2).std())

    # ---- 形状 ----

    def find_circles(
        self,
        area: Rect,
        radius: tuple[float, float],
        *,
        min_perfectness: float,
        label: str,
    ) -> list[Circle]:
        """区域里找到的圆：灰度图上用 OpenCV 的 HoughCircles（HOUGH_GRADIENT_ALT）找，半径在 radius 之间（占画面高度的比例）。

        返回的圆心是整张图上的比例坐标，半径占画面高度的比例。min_perfectness 是圆要多完整（0 到 1），
        线条连成的那一圈越像圆越高；被别的东西挡住一段、和旁边的线条连在一起时会变低。
        """
        height, width = self.bgr.shape[:2]
        gray = cv2.cvtColor(self._area(area, label), cv2.COLOR_BGR2GRAY)
        found = cv2.HoughCircles(
            gray,
            cv2.HOUGH_GRADIENT_ALT,
            dp=1.5,
            minDist=5,
            # 取线条（Canny）的高门槛，压得低：白色主题上图标和背景只差 20 左右的亮度
            param1=30,
            param2=min_perfectness,
            minRadius=round(radius[0] * height),
            maxRadius=round(radius[1] * height),
        )
        if found is None:
            return []
        (left, top), _ = area
        return [
            ((left + float(x) / width, top + float(y) / height), float(r) / height)
            for x, y, r in found.reshape(-1, 3)
        ]

    def rectangle_overlap(self, rect: Rect, *, label: str) -> float:
        """画面上和 rect 最对得上的闭合方框，两者的重合度（交集面积除以并集面积，0 到 1）。

        整张图取线条（Canny）后，用 OpenCV 的 findContours 取出所有闭合轮廓，approxPolyDP 简化成多边形
        （和原轮廓差不超过周长的 2%），只看四个顶点的，取它的外接框和 rect 比。
        方框的边和旁边的线条连在一起、被一条线切开时，取到的就不是这个方框。
        """
        self._mark(rect, label)
        height, width = self.bgr.shape[:2]
        (left, top), (right, bottom) = rect
        want = (left * width, top * height, right * width, bottom * height)
        want_area = (want[2] - want[0]) * (want[3] - want[1])
        lines = self._lines(self.bgr)
        # 线条加粗一圈，断开一两个像素的边也能连成闭合的轮廓
        lines = cv2.dilate(lines, np.ones((3, 3), np.uint8))
        contours, _ = cv2.findContours(lines, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        best = 0.0
        for contour in contours:
            # 比 rect 小一半以上的不可能对得上，不用简化
            if cv2.contourArea(contour) < want_area / 2:
                continue
            polygon = cv2.approxPolyDP(contour, 0.02 * cv2.arcLength(contour, True), True)
            if len(polygon) != 4:
                continue
            x, y, w, h = cv2.boundingRect(polygon)
            overlap_x = max(0.0, min(x + w, want[2]) - max(x, want[0]))
            overlap_y = max(0.0, min(y + h, want[3]) - max(y, want[1]))
            inter = overlap_x * overlap_y
            best = max(best, inter / (w * h + want_area - inter))
        return best

    def line_ratio(
        self, rect: Rect, direction: Literal["horizontal", "vertical"], *, label: str
    ) -> float:
        """rect 这一窄条里有没有一条横线或竖线：线经过的地方占多少，0 到 1。

        横线按列数：rect 里一列上有一个像素是线，这一列就算有线；竖线按行数。
        rect 取几个像素宽，线偏一两个像素也算得上。
        取线只对 rect 外面再放宽 5 个像素的这一小块做，不对整张图做：快，放宽是为了 rect 边上的线也取得到。
        """
        margin = 5
        self._mark(rect, label)
        height, width = self.bgr.shape[:2]
        (left, top), (right, bottom) = rect
        x0, y0, x1, y1 = (
            round(left * width),
            round(top * height),
            round(right * width),
            round(bottom * height),
        )
        pad_x0, pad_y0 = max(0, x0 - margin), max(0, y0 - margin)
        lines = self._lines(self.bgr[pad_y0 : y1 + margin, pad_x0 : x1 + margin])
        inside = lines[y0 - pad_y0 : y1 - pad_y0, x0 - pad_x0 : x1 - pad_x0] > 0
        axis = 0 if direction == "horizontal" else 1
        return float(inside.any(axis=axis).mean())

    def slanted_line_ratio(self, line: Line, *, label: str) -> float:
        """line 这条斜线上有没有线：有线的行占多少，0 到 1。

        从 line 的一头到另一头一行一行看：这一行上 line 经过的位置，左右 _SLANT_TOLERANCE 以内有一个像素是线，
        这一行就算有线。line 的两头要一上一下，不然抛 ValueError；横线、竖线用 line_ratio。
        取线和 line_ratio 一样，只对 line 外面再放宽几个像素的这一小块做。出错存图时画的是 line 外面的方框。
        """
        margin = 5
        (xa, ya), (xb, yb) = line
        if ya == yb:
            raise ValueError(f"斜线的两头要一上一下：{line}")
        self._mark(((min(xa, xb), min(ya, yb)), (max(xa, xb), max(ya, yb))), label)
        height, width = self.bgr.shape[:2]
        tolerance = max(1, round(self._SLANT_TOLERANCE * height))
        top, bottom = round(min(ya, yb) * height), round(max(ya, yb) * height)
        rows = np.arange(top, bottom)
        # 每一行上 line 经过的 x
        xs = np.round((xa + (rows / height - ya) * (xb - xa) / (yb - ya)) * width).astype(int)
        pad = margin + tolerance
        x0, y0 = max(0, int(xs.min()) - pad), max(0, top - margin)
        lines = self._lines(self.bgr[y0 : bottom + margin, x0 : int(xs.max()) + pad + 1]) > 0
        found = [
            lines[y - y0, max(0, x - x0 - tolerance) : x - x0 + tolerance + 1].any()
            for y, x in zip(rows, xs, strict=True)
        ]
        return float(np.mean(found))

    @classmethod
    def _lines(cls, bgr: np.ndarray) -> np.ndarray:
        """取线条（Canny）：是线的像素 255，不是 0。"""
        low, high = cls._LINE_THRESHOLDS
        return cv2.Canny(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), low, high)

    def similarity(
        self, area: Rect, template: Template, *, label: str, gray: bool = False
    ) -> float:
        """template 在 area 里最像的位置有多像，0 到 1；area 比 template 小时返回 0。怎么比见 best_match。"""
        found = self.best_match(area, template, label=label, gray=gray)
        return 0.0 if found is None else found[0]

    def best_match(
        self,
        area: Rect,
        template: Template,
        *,
        label: str,
        white: tuple[Hsv, Hsv] | None = None,
        gray: bool = False,
    ) -> tuple[float, Point] | None:
        """template 在 area 里最像的位置：返回 (有多像, template 中心的比例坐标)，有多像是 0 到 1
        （OpenCV 的 matchTemplate，1 - TM_SQDIFF_NORMED，用 minMaxLoc 取最像的位置）。area 比 template 小时返回 None。

        template 是从 720p 截图上裁下来的小图，在 area 里挪着找；这张图不是 720 行时按高度等比缩放，
        template 另外给了这个分辨率上的样子的，直接用给的。
        淡入、放大出现的画面，动画没放完时颜色、大小都和 template 对不上，分数低。
        template 有透明通道时只比不透明的像素，背景会变的图标用这个。
        传了 white 就先把 area 变成黑白的再比：HSV 在 white 两个值之间的是白，其余是黑，template 也要是黑白的。
        gray：两边都转成灰度，各自减掉平均亮度再比（TM_CCOEFF_NORMED），整个图标被染了色的用这个，不和 white 一起用。
        """
        region = self._area(area, label)
        height, width = self.bgr.shape[:2]
        # 参照图有这张截图的分辨率上的样子就直接用，没有的拿 720p 的按高度等比缩放
        exact = template.others.get(height)
        pattern, mask = (template.bgr, template.mask) if exact is None else exact
        scale = height / 720 if exact is None else 1
        if white is not None:
            region = cv2.inRange(cv2.cvtColor(region, cv2.COLOR_BGR2HSV), *white)
            pattern = cv2.cvtColor(pattern, cv2.COLOR_BGR2GRAY)
        elif gray:
            region = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
            pattern = cv2.cvtColor(pattern, cv2.COLOR_BGR2GRAY)
        if scale != 1:
            size = (round(pattern.shape[1] * scale), round(pattern.shape[0] * scale))
            pattern = cv2.resize(pattern, size, interpolation=cv2.INTER_AREA)
            if mask is not None:
                mask = cv2.resize(mask, size, interpolation=cv2.INTER_NEAREST)
        if region.shape[0] < pattern.shape[0] or region.shape[1] < pattern.shape[1]:
            return None
        if gray:
            # 越像越大，换成和 TM_SQDIFF_NORMED 一样越像越小
            scores = 1 - cv2.matchTemplate(region, pattern, cv2.TM_CCOEFF_NORMED, mask=mask)
        else:
            scores = cv2.matchTemplate(region, pattern, cv2.TM_SQDIFF_NORMED, mask=mask)
        # 带透明通道时，挪到全黑的地方分母是 0，算出来不是数，当作一点都不像；gray 时挪到颜色全一样的地方也是
        scores = np.nan_to_num(scores, nan=1.0, posinf=1.0, neginf=1.0)
        difference, _, (x, y), _ = cv2.minMaxLoc(scores)
        # 和 _area 裁剪时一样取整，算出区域左上角在整张图上的像素位置
        (left, top), _ = area
        center = (
            (round(left * width) + x + pattern.shape[1] / 2) / width,
            (round(top * height) + y + pattern.shape[0] / 2) / height,
        )
        return 1 - float(difference), center

    # ---- 存图 ----

    def with_arrow(
        self, start: Point, direction: tuple[float, float], length: float
    ) -> "Screenshot":
        """复制一张，从 start 朝 direction（往右、往下各多少，只看方向）画一个红色箭头，长 length（占画面高度的比例）。

        direction 是 (0, 0) 时不画。
        """
        bgr = self.bgr.copy()
        height, width = bgr.shape[:2]
        right, down = direction
        norm = (right**2 + down**2) ** 0.5
        if norm:
            x, y = round(start[0] * width), round(start[1] * height)
            pixels = length * height / norm
            end = (round(x + right * pixels), round(y + down * pixels))
            cv2.arrowedLine(bgr, (x, y), end, (0, 0, 255), 5, cv2.LINE_AA, tipLength=0.25)
        return Screenshot(bgr, self.time)

    def jpeg(self) -> bytes:
        """原样编码成 JPEG 字节，不画检查过的区域。"""
        ok, data = cv2.imencode(".jpg", self.bgr)
        if not ok:
            raise ValueError("无法编码成 JPEG")
        return data.tobytes()

    def save(self, path: Path) -> None:
        """原样存成图片文件（格式看 path 的后缀），不画检查过的区域。"""
        path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(path), self.bgr)

    def save_with_marks(self, path: Path) -> None:
        """把检查过的区域画成框、框旁边写上说明，存成图片文件（格式看 path 的后缀）。出错时用。"""
        image = Image.fromarray(cv2.cvtColor(self.bgr, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(image)
        width, height = image.size
        font_size = max(12, height // 45)
        font = self._label_font(font_size)
        for index, (rect, label) in enumerate(self.marks):
            color = self._MARK_COLORS[index % len(self._MARK_COLORS)]
            (left, top), (right, bottom) = rect
            box = (left * width, top * height, right * width, bottom * height)
            draw.rectangle(box, outline=color, width=max(2, height // 360))
            # 说明写在框的上边外面；框贴着图的上边时放不下，就写在框里面
            anchor = "ld" if box[1] >= font_size * 1.5 else "la"
            text_box = draw.textbbox((box[0], box[1]), label, font=font, anchor=anchor)
            draw.rectangle(text_box, fill=(0, 0, 0))
            draw.text((box[0], box[1]), label, fill=color, font=font, anchor=anchor)
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path)

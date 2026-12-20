"""Screenshot：一张截图和它上面的检查。

区域用比例坐标 ((左, 上), (右, 下))，数值是占图片宽高的比例，和分辨率无关。
截图保持原始大小，不缩放，直接按比例裁剪。
要用像素数的地方（图标匹配、连通区域大小）都写成占画面高度的比例，用的时候再乘上这张图的高度。
颜色用 OpenCV 的 HSV：H 取 0 到 180，S、V 取 0 到 255。
"""

import re
import time
from difflib import SequenceMatcher
from functools import cache
from pathlib import Path
from typing import Literal

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from rapidocr_onnxruntime import RapidOCR

from control_switch.types import Circle, Hsv, Mark, Picture, Point, Rect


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

    def __init__(self, picture: Picture, taken: float | None = None):
        """picture: 截图的 JPEG 或 PNG 字节，或者 BGR 数组（采集卡读到的帧）。字节解码失败抛 ValueError。
        带透明通道的 PNG（图标模板）：透明通道存进 mask，比的时候只比不透明的像素。

        taken: 截图的时间（time.time()），不给就是现在。
        """
        # Switch 的截图本身没有黑边，不去黑边：整屏很暗的画面（比如战败时黑屏上只有一条对话框）
        # 去黑边会把画面内容裁掉，按比例找的范围就全错位了
        self.bgr: np.ndarray
        # 不透明的像素是 255、透明的是 0；没有透明通道是 None
        self.mask: np.ndarray | None
        self.bgr, self.mask = (
            self._decode(picture) if isinstance(picture, bytes) else (picture, None)
        )
        self.time = time.time() if taken is None else taken
        # 这张图上检查过的区域和检查的说明，出错存图时画出来
        self.marks: list[Mark] = []

    @staticmethod
    def _decode(data: bytes) -> tuple[np.ndarray, np.ndarray | None]:
        """解码成 BGR 数组和透明通道（没有是 None）。"""
        # 空字节 cv2.imdecode 会抛 cv2.error，不是 None
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED) if data else None
        if image is None:
            raise ValueError("无法解码图片")
        if image.ndim == 2:
            return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR), None
        if image.shape[2] == 4:
            return np.ascontiguousarray(image[:, :, :3]), image[:, :, 3]
        return image, None

    @staticmethod
    @cache
    def _shared_ocr() -> RapidOCR:
        """整个程序共用一个识别器，第一次读文字时才创建：创建一次要 0.11 秒，还要加载模型，
        不能每张截图都创建；只判断颜色、黑屏的地方用不到它。"""
        return RapidOCR()

    @staticmethod
    def _contains(found: str, text: str, min_similarity: float) -> bool:
        """识别出的文字 found 里有没有 text。

        去掉空白和标点后，在 found 里滑一个和 text 等长的窗口，
        任何一处相似度达到 min_similarity 就算有。
        """
        found, text = (re.sub(r"[\s，。！？、,.!?…：:]", "", value) for value in (found, text))
        window = len(text)
        return any(
            SequenceMatcher(None, found[start : start + window], text).ratio() >= min_similarity
            for start in range(max(1, len(found) - window + 1))
        )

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
        """识别区域内的一行文字，没有文字返回空字符串。

        区域里要正好是一行字：只识别、不先检测文字在哪里，比检测加识别快几十倍
        （真机截图上 0.01 秒对 0.5 秒）。识别结果的置信度低于 0.5 时当作没有字，
        所以空的区域也能直接用来判断「有没有字」。
        """
        min_text_score = 0.5
        result, _ = self._shared_ocr()(
            self._area(rect, label), use_det=False, use_cls=False, use_rec=True
        )
        if not result:
            return ""
        text = str(result[0][0])
        score = float(result[0][1])
        return text.strip() if score >= min_text_score else ""

    def has_text(self, rect: Rect, text: str, min_similarity: float = 0.8, *, label: str) -> bool:
        """区域内识别到的文字里，有没有 text。OCR 偶尔会错字，按文字相似度算。"""
        return self._contains(self.read_text(rect, label=label), text, min_similarity)

    # ---- 颜色 ----

    def color_ratio(self, rect: Rect, lower: Hsv, upper: Hsv, *, label: str) -> float:
        """区域内 HSV 在 lower 到 upper 之间的像素占比，0 到 1。"""
        hsv = cv2.cvtColor(self._area(rect, label), cv2.COLOR_BGR2HSV)
        return float(cv2.inRange(hsv, lower, upper).mean()) / 255

    def has_color(
        self, rect: Rect, lower: Hsv, upper: Hsv, min_ratio: float, *, label: str
    ) -> bool:
        """区域内指定颜色的像素占比是否超过 min_ratio。"""
        return self.color_ratio(rect, lower, upper, label=label) > min_ratio

    def color_spread(self, rect: Rect, *, label: str) -> float:
        """区域内 B、G、R 三个通道各自的标准差加起来：一片纯色接近 0，有图案就大。"""
        return float(np.std(self._area(rect, label), axis=(0, 1)).sum())

    def is_black(self) -> bool:
        """是不是黑屏：亮度不超过 50 的像素占比至少 98%，并且亮度的标准差不超过 10。只看当前这一张。"""
        dark_value, dark_ratio, dark_std = 50, 0.98, 10
        # HSV 的 V 就是 B、G、R 三个通道里最大的那个
        value = self.bgr.max(axis=2)
        return float((value <= dark_value).mean()) >= dark_ratio and float(value.std()) <= dark_std

    # ---- 形状 ----

    def has_circle(
        self,
        area: Rect,
        circle: Circle,
        *,
        radius_tolerance: float,
        center_tolerance: float,
        min_perfectness: float,
        label: str,
    ) -> bool:
        """区域里有没有这个圆：灰度图上用 OpenCV 的 HoughCircles（HOUGH_GRADIENT_ALT）找圆，
        圆心离 circle 的圆心不超过 center_tolerance、半径和 circle 差不超过 radius_tolerance 的算。

        两个容差都是占画面高度的比例。min_perfectness 是圆要多完整（0 到 1），线条连成的那一圈越像圆越高；
        被别的东西挡住一段、和旁边的线条连在一起时会变低。
        """
        (center_x, center_y), radius = circle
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
            minRadius=round((radius - radius_tolerance) * height),
            maxRadius=round((radius + radius_tolerance) * height),
        )
        if found is None:
            return False
        (left, top), _ = area
        return any(
            abs((left * width + x) - center_x * width) <= center_tolerance * height
            and abs((top * height + y) - center_y * height) <= center_tolerance * height
            for x, y, _ in found.reshape(-1, 3)
        )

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

    @classmethod
    def _lines(cls, bgr: np.ndarray) -> np.ndarray:
        """取线条（Canny）：是线的像素 255，不是 0。"""
        low, high = cls._LINE_THRESHOLDS
        return cv2.Canny(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), low, high)

    def similarity(self, rect: Rect, template: "Screenshot", *, label: str) -> float:
        """rect 这块和 template 有多像，0 到 1：template 是从别的截图的 rect 这块裁下来的图。

        在 rect 外面再放宽占画面高度 SEARCH_MARGIN 的范围里挪着比（OpenCV 的 matchTemplate，TM_SQDIFF_NORMED），
        取最像的那个位置，画面差一两个像素也认得出。template 和 rect 的像素大小不一样时先缩放成一样。
        淡入、放大出现的画面，动画没放完时颜色、大小都和 template 对不上，分数低。
        template 有透明通道时只比不透明的像素，背景会变的图标用这个。
        """
        margin = 6 / 720
        self._mark(rect, label)
        height, width = self.bgr.shape[:2]
        (left, top), (right, bottom) = rect
        x0, y0, x1, y1 = (
            round(left * width),
            round(top * height),
            round(right * width),
            round(bottom * height),
        )
        pattern, mask = template.bgr, template.mask
        if pattern.shape[:2] != (y1 - y0, x1 - x0):
            pattern = cv2.resize(pattern, (x1 - x0, y1 - y0))
            if mask is not None:
                mask = cv2.resize(mask, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
        pad = round(margin * height)
        area = self.bgr[max(0, y0 - pad) : y1 + pad, max(0, x0 - pad) : x1 + pad]
        scores = cv2.matchTemplate(area, pattern, cv2.TM_SQDIFF_NORMED, mask=mask)
        # 带透明通道时，挪到全黑的地方分母是 0，算出来不是数，当作一点都不像
        return 1 - float(np.nan_to_num(scores, nan=1.0, posinf=1.0).min())

    def template_score(self, rect: Rect, template: "Screenshot", *, label: str) -> float:
        """template 在 rect 里最像的位置有多像，-1 到 1（OpenCV 的 matchTemplate，TM_CCOEFF_NORMED）。

        template 是从 720p 截图上裁下来的小图，比 rect 小，在 rect 里挪着找；这张图不是 720 行时按高度等比缩放。
        template 有透明通道时只比不透明的像素。整块颜色一样的地方算不出来，当作 0。
        """
        area = self._area(rect, label)
        pattern, mask = template.bgr, template.mask
        scale = self.bgr.shape[0] / 720
        if scale != 1:
            size = (round(pattern.shape[1] * scale), round(pattern.shape[0] * scale))
            pattern = cv2.resize(pattern, size, interpolation=cv2.INTER_AREA)
            if mask is not None:
                mask = cv2.resize(mask, size, interpolation=cv2.INTER_NEAREST)
        if area.shape[0] < pattern.shape[0] or area.shape[1] < pattern.shape[1]:
            return 0.0
        scores = cv2.matchTemplate(area, pattern, cv2.TM_CCOEFF_NORMED, mask=mask)
        return float(np.nan_to_num(scores, nan=0.0, posinf=0.0, neginf=0.0).max())

    def find_shape(
        self,
        area: Rect,
        lower: Hsv,
        upper: Hsv,
        shape: "Screenshot",
        *,
        size: tuple[float, float],
        max_difference: float,
        label: str,
    ) -> Point | None:
        """在区域里找颜色在 lower 到 upper 之间、轮廓和 shape 一样的一块，返回它的中心（比例坐标）；没有返回 None。

        shape 是黑底白图，取里面最大的白色轮廓。区域里按颜色取出的每块轮廓，面积在 size 之间的
        （占画面高度平方的比例）和 shape 用 OpenCV 的 matchShapes（CONTOURS_MATCH_I1）比，
        差不超过 max_difference 的里面取最像的。matchShapes 不管大小和位置，只比形状。
        """
        height, width = self.bgr.shape[:2]
        hsv = cv2.cvtColor(self._area(area, label), cv2.COLOR_BGR2HSV)
        contours, _ = cv2.findContours(
            cv2.inRange(hsv, lower, upper), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE
        )
        gray = cv2.cvtColor(shape.bgr, cv2.COLOR_BGR2GRAY)
        references, _ = cv2.findContours(
            (gray > 127).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE
        )
        reference = max(references, key=cv2.contourArea)
        smallest, largest = size[0] * height * height, size[1] * height * height
        best: tuple[float, Point] | None = None
        for contour in contours:
            if not smallest <= cv2.contourArea(contour) <= largest:
                continue
            difference = cv2.matchShapes(contour, reference, cv2.CONTOURS_MATCH_I1, 0)
            if difference > max_difference or (best is not None and difference >= best[0]):
                continue
            moments = cv2.moments(contour)
            (left, top), _ = area
            center = (
                left + moments["m10"] / moments["m00"] / width,
                top + moments["m01"] / moments["m00"] / height,
            )
            best = (difference, center)
        return None if best is None else best[1]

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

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

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from rapidocr_onnxruntime import RapidOCR

from control_switch.types import Circle, Hsv, Mark, Picture, Point, Rect, Segment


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
        # 空字节 cv2.imdecode 会抛 cv2.error，不是 None
        bgr = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
        if bgr is None:
            raise ValueError("无法解码图片")
        return bgr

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

    def is_black(self) -> bool:
        """是不是黑屏：亮度不超过 50 的像素占比至少 98%，并且亮度的标准差不超过 10。只看当前这一张。"""
        dark_value, dark_ratio, dark_std = 50, 0.98, 10
        # HSV 的 V 就是 B、G、R 三个通道里最大的那个
        value = self.bgr.max(axis=2)
        return float((value <= dark_value).mean()) >= dark_ratio and float(value.std()) <= dark_std

    # ---- 轮廓 ----

    # 线条允许离轮廓多远，占画面高度的比例：720p 上 6 个像素。
    # 圆形图标下面的阴影、深色主题圆边上的噪点、选中框都离轮廓几个像素，要算在轮廓上
    OUTLINE_TOLERANCE = 6 / 720

    def outline_overlap(
        self,
        area: Rect,
        *,
        segments: tuple[Segment, ...] = (),
        boxes: tuple[Rect, ...] = (),
        circles: tuple[Circle, ...] = (),
        ignore_boxes: tuple[Rect, ...] = (),
        ignore_circles: tuple[Circle, ...] = (),
        label: str,
    ) -> tuple[float, float]:
        """区域里的线条和给的轮廓（线段、方框的四条边、圆）对得上多少，返回（找到，干净），都是 0 到 1。

        按这张图的大小把轮廓画出来，再和这张图的线条（边缘）比：
        找到：轮廓上的点，附近（OUTLINE_TOLERANCE 以内）有线条的占多少；
        干净：区域里的线条，落在轮廓附近的占多少，多出别的东西就会变低。
        ignore_boxes、ignore_circles 里的地方（会变的游戏图、文字、图案）不比。
        取线条的门槛压得很低：白色主题上图标和背景只差 20 左右的亮度，轮廓也要取得到。
        """
        self._mark(area, label)
        height, width = self.bgr.shape[:2]
        (left, top), (right, bottom) = area
        origin = (round(left * width), round(top * height))
        size = (round(bottom * height) - origin[1], round(right * width) - origin[0])

        def pixel(point: Point) -> tuple[int, int]:
            return round(point[0] * width) - origin[0], round(point[1] * height) - origin[1]

        compared = np.ones(size, np.uint8)
        for corner, opposite in ignore_boxes:
            cv2.rectangle(compared, pixel(corner), pixel(opposite), 0, -1)
        for center, radius in ignore_circles:
            cv2.circle(compared, pixel(center), round(radius * height), 0, -1)
        outline = np.zeros(size, np.uint8)
        for start, end in segments:
            cv2.line(outline, pixel(start), pixel(end), 1)
        for corner, opposite in boxes:
            cv2.rectangle(outline, pixel(corner), pixel(opposite), 1)
        for center, radius in circles:
            cv2.circle(outline, pixel(center), round(radius * height), 1)
        # 轮廓落在不比的地方（比如被头像盖住的那段方框）也不算
        outline_points = (outline & compared) > 0
        all_lines = cv2.Canny(cv2.cvtColor(self.bgr, cv2.COLOR_BGR2GRAY), 10, 30) > 0
        lines = all_lines[origin[1] : origin[1] + size[0], origin[0] : origin[0] + size[1]]
        lines = lines & (compared > 0)

        tolerance = round(self.OUTLINE_TOLERANCE * height)
        widen = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * tolerance + 1, 2 * tolerance + 1))
        near_lines = cv2.dilate(lines.astype(np.uint8), widen) > 0
        near_outline = cv2.dilate(outline_points.astype(np.uint8), widen) > 0
        found = (outline_points & near_lines).sum() / max(outline_points.sum(), 1)
        clean = (lines & near_outline).sum() / max(lines.sum(), 1)
        return float(found), float(clean)

    # ---- 存图 ----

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

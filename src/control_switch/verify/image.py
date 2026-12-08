"""检查截图内容。

区域用比例坐标 ((左, 上), (右, 下))，数值是占图片宽高的比例，和分辨率无关。
截图保持原始大小，不去黑边、不缩放，直接按比例裁剪。
要用像素数的地方（图标匹配、连通区域大小）都写成占画面高度的比例，用的时候再乘上这张图的高度。
颜色用 OpenCV 的 HSV：H 取 0 到 180，S、V 取 0 到 255。
"""

from functools import cache
from typing import Literal

import cv2
import numpy as np
from rapidocr_onnxruntime import RapidOCR

from control_switch.types import Hsv, Mark, Picture, Rect

from .text import contains


class ImageChecker:
    """对一张截图做各种检查。截图只解码一次，同一张图的多次检查共用。"""

    def __init__(self, image: Picture):
        """image: 截图的 JPEG 或 PNG 字节，或者 BGR 数组（采集卡读到的帧，直接用，不解码）。解码失败会抛 ValueError。"""
        # Switch 的截图本身没有黑边，不去黑边：整屏很暗的画面（比如战败时黑屏上只有一条对话框）
        # 去黑边会把画面内容裁掉，按比例找的范围就全错位了
        if isinstance(image, np.ndarray):
            img = image
            self._raw = b""
        else:
            # 空字节 cv2.imdecode 会抛 cv2.error，不是 None
            img = cv2.imdecode(np.frombuffer(image, np.uint8), cv2.IMREAD_COLOR) if image else None
            if img is None:
                raise ValueError("无法解码图片")
            # Switch 给的原始字节留着，存图时直接写进文件，不再压缩第二次
            self._raw = image
        self._bgr = img
        self._hsv = cv2.cvtColor(self._bgr, cv2.COLOR_BGR2HSV)
        self._gray = cv2.cvtColor(self._bgr, cv2.COLOR_BGR2GRAY)
        # 这张图上检查过的区域和检查的说明，出错存图时画出来
        self.marks: list[Mark] = []

    @staticmethod
    @cache
    def _shared_ocr() -> RapidOCR:
        """整个程序共用一个识别器，第一次读文字时才创建：创建一次要 0.11 秒，还要加载模型，
        不能每张截图都创建；只判断颜色、黑屏的地方（比如启动时的设备检查）用不到它。"""
        return RapidOCR()

    @staticmethod
    def _pixels(img: np.ndarray, rect: Rect) -> tuple[int, int, int, int]:
        """比例坐标换成这张图上的像素：(左, 上, 右, 下)。"""
        h, w = img.shape[:2]
        (left, top), (right, bottom) = rect
        return round(left * w), round(top * h), round(right * w), round(bottom * h)

    @classmethod
    def _crop(cls, img: np.ndarray, rect: Rect) -> np.ndarray:
        """按比例坐标裁剪。"""
        x0, y0, x1, y1 = cls._pixels(img, rect)
        return img[y0:y1, x0:x1]

    @property
    def bgr(self) -> np.ndarray:
        """截图的彩色图（BGR），原始大小。"""
        return self._bgr

    def save(self, path: str) -> None:
        """把截图存成图片文件，格式按扩展名。

        原始字节是 JPEG、要存的也是 .jpg 时直接写原始字节，和 Switch 给的完全一样；
        其它情况把像素重新编码。
        """
        is_jpeg = self._raw[:2] == b"\xff\xd8"
        if is_jpeg and path.lower().endswith((".jpg", ".jpeg")):
            with open(path, "wb") as file:
                file.write(self._raw)
            return
        if not cv2.imwrite(path, self.bgr):
            raise OSError(f"无法写入图片：{path}")

    def mark(self, rect: Rect, label: str) -> None:
        """记下检查过的区域和检查的说明。直接用 bgr 做判断的地方自己调用，用 ImageChecker 的方法时会自动记。

        label 写这次检查在判断什么，出错存图时写在框旁边。同一个区域、同一个说明只记一次。
        """
        mark = Mark(rect, label)
        if mark not in self.marks:
            self.marks.append(mark)

    def _area(self, image: np.ndarray, rect: Rect, label: str) -> np.ndarray:
        """按比例裁剪 image，并记下这个区域和检查的说明。"""
        self.mark(rect, label)
        return self._crop(image, rect)

    def crop(
        self, rect: Rect, channel: Literal["bgr", "gray", "hsv"] = "bgr", *, label: str
    ) -> np.ndarray:
        """按比例裁剪截图。channel: bgr（彩色）、gray（灰度）或 hsv。"""
        image = {"bgr": self._bgr, "gray": self._gray, "hsv": self._hsv}[channel]
        return self._area(image, rect, label)

    # ---- 文字 ----

    def read_text(self, rect: Rect, *, label: str) -> str:
        """识别区域内的一行文字，没有文字返回空字符串。

        区域里要正好是一行字：只识别、不先检测文字在哪里，比检测加识别快几十倍
        （真机截图上 0.01 秒对 0.5 秒）。识别结果的置信度低于 0.5 时当作没有字，
        所以空的区域也能直接用来判断「有没有字」。要读多行的区域用 text_lines。
        """
        return self._recognize(self._area(self._bgr, rect, label))

    def _recognize(self, area: np.ndarray) -> str:
        """识别一块区域里的一行文字，置信度低于 0.5 当作没有字。"""
        min_text_score = 0.5
        result, _ = self._shared_ocr()(area, use_det=False, use_cls=False, use_rec=True)
        if not result:
            return ""
        text = str(result[0][0])
        score = float(result[0][1])
        return text.strip() if score >= min_text_score else ""

    def text_lines(self, rect: Rect, *, label: str) -> list[tuple[str, Rect]]:
        """识别区域内的每一行文字，返回 (文字, 这一行文字所在的区域)，从上到下排列。

        返回的区域是整张截图上的比例坐标，可以直接交给 ImageChecker 的其他方法。
        """
        height, width = self.bgr.shape[:2]
        x0, y0, _, _ = self._pixels(self.bgr, rect)
        result, _ = self._shared_ocr()(self.crop(rect, label=label))
        lines = []
        for box, text, _score in result or []:
            xs = [float(point[0]) for point in box]
            ys = [float(point[1]) for point in box]
            line_rect = (
                ((x0 + min(xs)) / width, (y0 + min(ys)) / height),
                ((x0 + max(xs)) / width, (y0 + max(ys)) / height),
            )
            lines.append((text, line_rect))
        return sorted(lines, key=lambda line: line[1][0][1])

    def has_text(self, rect: Rect, text: str, min_similarity: float = 0.8, *, label: str) -> bool:
        """区域内识别到的文字里，有没有 text。OCR 偶尔会错字，按 verify.text.contains 的相似度算。"""
        return contains(self.read_text(rect, label=label), text, min_similarity)

    # ---- 颜色和亮度 ----

    def brightness(self, rect: Rect, *, label: str) -> float:
        """区域的平均亮度，0 到 255。"""
        return float(self._area(self._gray, rect, label).mean())

    def color_ratio(self, rect: Rect, lower: Hsv, upper: Hsv, *, label: str) -> float:
        """区域内 HSV 在 lower 到 upper 之间的像素占比，0 到 1。"""
        mask = cv2.inRange(self._area(self._hsv, rect, label), lower, upper)
        return float(mask.mean()) / 255

    def has_color(
        self, rect: Rect, lower: Hsv, upper: Hsv, min_ratio: float, *, label: str
    ) -> bool:
        """区域内指定颜色的像素占比是否超过 min_ratio。"""
        return self.color_ratio(rect, lower, upper, label=label) > min_ratio

    def edge_ratio(self, rect: Rect, *, label: str) -> float:
        """区域内 Canny 边缘像素的占比，0 到 1。

        空白、渐变、大块纯色接近 0，有轮廓和细节的地方更高。用来看画面里的东西有没有画出来。
        """
        edges = cv2.Canny(self._area(self._gray, rect, label), 50, 150)
        return float((edges > 0).mean())

    def difference(self, other: "ImageChecker", rect: Rect, *, label: str) -> float:
        """这张图的 rect 区域和 other 的同一块差多少：灰度的平均绝对差，0 到 255。两张图都记下这个区域。

        用来看一次操作之后这一块画面变了没有。两张图要一样大。
        """
        other.mark(rect, label)
        return float(
            np.mean(
                cv2.absdiff(self._area(self._gray, rect, label), other._crop(other._gray, rect))
            )
        )

    def is_black(self) -> bool:
        """是不是黑屏：亮度不超过 50 的像素占比至少 98%，并且亮度的标准差不超过 10。只看当前这一张。"""
        dark_value, dark_ratio, dark_std = 50, 0.98, 10
        value = self._hsv[:, :, 2]
        return float((value <= dark_value).mean()) >= dark_ratio and float(value.std()) <= dark_std

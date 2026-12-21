"""Template：画面类拿来和截图比的参照图。"""

from pathlib import Path

import cv2
import numpy as np


class Template:
    """一张参照图的 PNG：从 720p 截图上裁下来的图标、文字，或者只取轮廓的黑底白图。

    带透明通道的 PNG，透明通道存进 mask，比的时候只比不透明的像素，背景会变的图标用这个。
    """

    def __init__(self, path: Path):
        """读不出 path 时抛 ValueError。"""
        image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        if image is None:
            raise ValueError(f"无法读取模板 {path}")
        self.bgr: np.ndarray
        # 不透明的像素是 255、透明的是 0；没有透明通道是 None
        self.mask: np.ndarray | None
        if image.ndim == 2:
            self.bgr, self.mask = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR), None
        elif image.shape[2] == 4:
            self.bgr, self.mask = np.ascontiguousarray(image[:, :, :3]), image[:, :, 3]
        else:
            self.bgr, self.mask = image, None

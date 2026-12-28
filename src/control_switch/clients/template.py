"""Template：画面类拿来和截图比的参照图。"""

from collections.abc import Mapping
from pathlib import Path

import cv2
import numpy as np


class Template:
    """一张参照图，大小和 720p 截图上的一样：图标、文字。

    带透明通道的，透明通道存进 mask，比的时候只比不透明的像素，背景会变的图标用这个。
    比别的分辨率的截图时，把它按画面高度等比缩放。在别的分辨率上不是 720p 的样子等比放大出来的
    （例如像素画的图标），另外给那个分辨率上的样子，比那个分辨率的截图时直接用给的，不缩放。
    """

    def __init__(self, source: Path | np.ndarray, others: Mapping[int, np.ndarray] | None = None):
        """source 是 PNG 的路径，或者已经读进来的图。读不出时抛 ValueError。

        others 是别的分辨率上的样子：画面高度（多少行）→ 已经读进来的图，没有的不用给。
        """
        image = (
            cv2.imread(str(source), cv2.IMREAD_UNCHANGED) if isinstance(source, Path) else source
        )
        if image is None:
            raise ValueError(f"无法读取模板 {source}")
        self.bgr: np.ndarray
        # 不透明的像素是 255、透明的是 0；没有透明通道是 None
        self.mask: np.ndarray | None
        self.bgr, self.mask = self._split(image)
        # 画面高度 → 那个分辨率上的样子和它的 mask
        self.others: dict[int, tuple[np.ndarray, np.ndarray | None]] = {
            height: self._split(other) for height, other in (others or {}).items()
        }

    @staticmethod
    def _split(image: np.ndarray) -> tuple[np.ndarray, np.ndarray | None]:
        """读进来的图分成 BGR 和 mask，没有透明通道的 mask 是 None。"""
        if image.ndim == 2:
            return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR), None
        if image.shape[2] == 4:
            return np.ascontiguousarray(image[:, :, :3]), image[:, :, 3]
        return image, None

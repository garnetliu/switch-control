"""TextReader：识别一张小图上的一行字。"""

import threading
from collections.abc import Sequence
from functools import cache
from typing import Any

import numpy as np
from rapidocr_onnxruntime import RapidOCR
from rapidocr_onnxruntime.ch_ppocr_rec.utils import CTCLabelDecode

from .text_choices import TextChoices


class _KeepProbabilities(CTCLabelDecode):
    """RapidOCR 识别结果的解码，解码前留下模型给每一位、每个字的概率，解码照原样。

    几台机器的线程共用一个识别器，每条线程只留自己最近一次识别的。
    换掉的是 RapidOCR 1.4.4 里 text_rec.postprocess_op 这个不公开的属性，升级 RapidOCR 时要再看一遍。
    """

    # RapidOCR 的字表里空白写作 "blank"
    _BLANK = "blank"

    def __init__(self, original: CTCLabelDecode):
        """沿用 original 的字表，不再从模型里读一遍。"""
        # 父类会在字表最前面加空白、最后面加空格，original 的已经加过了，先去掉
        super().__init__(character=original.character[1:-1])
        self._local = threading.local()

    def __call__(
        self, preds: np.ndarray, return_word_box: bool = False, **kwargs: Any
    ) -> list[tuple[str, float]]:
        # preds 是一批图的输出；只识别、不检测文字位置时一次一张，留第一张的
        self._local.probabilities = preds[0]
        return super().__call__(preds, return_word_box, **kwargs)

    @property
    def blank(self) -> int:
        """空白是输出的第几列。"""
        return self.character.index(self._BLANK)

    def last(self) -> np.ndarray:
        """这条线程最近一次识别时，模型对那一行字的输出：每一行是一位、每一列是一个字的概率。"""
        return self._local.probabilities


class TextReader:
    """识别一张小图上的一行字。整个程序共用一个，用 shared() 拿。

    图上要正好是一行字：只识别、不先检测文字在哪里，比检测加识别快几十倍（真机截图上 0.01 秒对 0.5 秒）。
    """

    # 识别结果的置信度低于它时当作没有字
    _MIN_SCORE = 0.5

    def __init__(self) -> None:
        self._ocr = RapidOCR()
        self._decode = _KeepProbabilities(self._ocr.text_rec.postprocess_op)
        self._ocr.text_rec.postprocess_op = self._decode
        # 每一组候选项第一次用时建好，以后同一组直接用
        self._choices: dict[tuple[str, ...], TextChoices] = {}

    @classmethod
    @cache
    def shared(cls) -> "TextReader":
        """整个程序共用的那一个，第一次用时才创建：创建一次要 0.11 秒，还要加载模型。"""
        return cls()

    def read(self, image: np.ndarray) -> str:
        """image（BGR 数组）上的一行字，没有字返回空字符串。"""
        result, _ = self._ocr(image, use_det=False, use_cls=False, use_rec=True)
        if not result:
            return ""
        text = str(result[0][0])
        score = float(result[0][1])
        return text.strip() if score >= self._MIN_SCORE else ""

    def choose(self, image: np.ndarray, choices: Sequence[str]) -> str | None:
        """image 上的一行字是 choices 里的哪一项：按模型每一位上每个字的概率挑最像的（见 TextChoices），
        读错字也能挑对。和 read 一样读不出字时返回 None。

        choices 要每次传同一组（同一个 tuple 最好），第一次用时要花时间建好，以后直接用。
        """
        if not self.read(image):
            return None
        key = tuple(choices)
        if key not in self._choices:
            self._choices[key] = TextChoices(key, self._decode.character, self._decode.blank)
        return self._choices[key].best(self._decode.last())

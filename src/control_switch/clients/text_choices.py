"""TextChoices：一组候选的字，按 OCR 模型每一位上每个字的概率挑出最像的一项。"""

from collections.abc import Sequence

import numpy as np


class TextChoices:
    """一组候选的字，给 OCR 模型的输出算每一项的分数，取分数最高的。

    模型对一行字输出的是每一位上每个字的概率（CTC：每一位可以是空白、可以和上一位重复），
    只取每一位概率最高的字会把别的可能丢掉，比如「千」被读成「干」时，分不出原来是「千针鱼」还是「万针鱼」。
    这里对每一项用 CTC 前向算法算「这一行字是它」的概率，读错一个字时，按那一位上各个字的概率分出谁更像。

    候选项里有模型字表里没有的字时，那一位当作任意一个字（不是空白的概率），模型永远读不出这个字，只能这样比。
    """

    # 不可能的情况的对数概率：概率 0 的对数
    _IMPOSSIBLE = -np.inf
    # 模型给的概率可能是 0，取对数前至少当作这么大，不然一个字的概率是 0，整项就算不可能
    _MIN_PROBABILITY = 1e-30

    def __init__(self, choices: Sequence[str], characters: Sequence[str], blank: int):
        """choices: 候选项；characters: 模型字表，第 i 个字是模型输出的第 i 列；blank: 空白是第几列。"""
        if not choices:
            raise ValueError("候选项是空的")
        self._choices = tuple(choices)
        index = {char: column for column, char in enumerate(characters)}
        # 模型字表里没有的字记作 -1，算分时换成任意一个字
        ids = [[index.get(char, -1) for char in choice] for choice in self._choices]
        count = len(ids)
        # 每一项展开成 空白 字 空白 字 … 空白，短的后面补空白，靠 _lengths 区分
        states = 2 * max(len(choice) for choice in ids) + 1
        labels = np.full((count, states), blank)
        lengths = np.zeros(count, dtype=int)
        for row, choice in enumerate(ids):
            labels[row, 1 : 2 * len(choice) : 2] = choice
            lengths[row] = 2 * len(choice) + 1
        self._blank = blank
        self._labels = labels
        self._lengths = lengths
        self._valid = np.arange(states)[None, :] < lengths[:, None]
        # 可以跳过中间的空白、从两位前直接过来：这一位是字，并且和两位前的字不一样
        self._can_skip = np.zeros((count, states), dtype=bool)
        self._can_skip[:, 2:] = (labels[:, 2:] != blank) & (labels[:, 2:] != labels[:, :-2])

    def best(self, probabilities: np.ndarray) -> str:
        """probabilities：模型对一行字的输出，每一行是一位、每一列是一个字的概率。返回分数最高的候选项。"""
        return self._choices[int(np.argmax(self._scores(probabilities)))]

    def _scores(self, probabilities: np.ndarray) -> np.ndarray:
        """每一项的对数概率（CTC 前向算法）。"""
        log_probabilities = np.log(np.maximum(probabilities, self._MIN_PROBABILITY))
        # 任意一个字：这一位不是空白的概率
        any_char = np.log(np.maximum(1 - probabilities[:, self._blank], self._MIN_PROBABILITY))
        known = np.where(self._labels >= 0, self._labels, self._blank)
        emit = np.where(
            self._labels >= 0, log_probabilities[:, known], any_char[:, None, None]
        )  # (位数, 项数, 展开后的长度)
        count, states = self._labels.shape
        alpha = np.full((count, states), self._IMPOSSIBLE)
        alpha[:, :2] = emit[0, :, :2]
        alpha = np.where(self._valid, alpha, self._IMPOSSIBLE)
        one = np.full((count, 1), self._IMPOSSIBLE)
        two = np.full((count, 2), self._IMPOSSIBLE)
        for step in range(1, len(probabilities)):
            from_previous = np.concatenate([one, alpha[:, :-1]], axis=1)
            from_skip = np.where(
                self._can_skip, np.concatenate([two, alpha[:, :-2]], axis=1), self._IMPOSSIBLE
            )
            alpha = np.logaddexp(np.logaddexp(alpha, from_previous), from_skip) + emit[step]
            alpha = np.where(self._valid, alpha, self._IMPOSSIBLE)
        rows = np.arange(count)
        # 停在最后一个字上或者它后面的空白上
        return np.logaddexp(alpha[rows, self._lengths - 1], alpha[rows, self._lengths - 2])

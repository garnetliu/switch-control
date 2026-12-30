"""TextChoices：一组候选的字，看 OCR 模型读到的一行字是其中哪一项，哪一项都不是也能看出来。"""

from collections.abc import Sequence

import numpy as np


class TextChoices:
    """一组候选的字，先排除对不上的，剩下的给 OCR 模型的输出算每一项的分数，取分数最高的。

    模型对一行字输出的是每一位上每个字的概率（CTC：每一位可以是空白、可以和上一位重复）。
    先排除：字数和模型读出来的字数差得多于 _MAX_DIFFERENT 个的；字不在这一行里的多于 _MAX_DIFFERENT 个的。
    「在」是把这一项对到这一行最合适的位置上，模型在那个位置读出来的就是这个字。
    实测在的字概率最低 0.67、不在的字最高 0.009，中间没有，所以不另外定概率的线。

    剩下的不止一项时（读错一个字，几项都只差一个字），只看每一位概率最高的字分不出来，
    比如「千」被读成「干」时，分不出原来是「千针鱼」还是「万针鱼」。
    这里对每一项用 CTC 前向算法算「这一行字是它」的概率，按那一位上各个字的概率分出谁更像。

    候选项里有模型字表里没有的字时，模型永远读不出这个字，那一位按「有字，又不像字表里的哪个字」算：
    有字（不是空白）的概率，减去最像的那个字的概率。不减的话，模型已经认准是「金」了，这里的分数也不比「金」低，
    「金鱼王」会挑成「鲶鱼王」（「鲶」不在字表里）。

    part 为真时不拿候选项和整行比，看这一行里有没有这一段：候选项前面、后面可以有别的字。
    做法是每一项展开时，开头、结尾各多一个「什么都行」的状态，这一行里不属于候选项的那些位都落在这两个状态上。
    字数那一步也跟着变：这一行可以比候选项长，只排除读出来的字数比候选项少超过 _MAX_DIFFERENT 个的。
    """

    # 字数最多差几个、不在这一行里的字最多几个：读错时一般只多一个或者少一个字
    _MAX_DIFFERENT = 1

    # 「什么都行」的状态在 _labels 里记作它，字表里没有的字记作 _UNKNOWN
    _ANYTHING = -2
    _UNKNOWN = -1
    # 不可能的情况的对数概率：概率 0 的对数
    _IMPOSSIBLE = -np.inf
    # 模型给的概率可能是 0，取对数前至少当作这么大，不然一个字的概率是 0，整项就算不可能
    _MIN_PROBABILITY = 1e-30

    def __init__(
        self, choices: Sequence[str], characters: Sequence[str], blank: int, *, part: bool = False
    ):
        """choices: 候选项；characters: 模型字表，第 i 个字是模型输出的第 i 列；blank: 空白是第几列；part: 见类的说明。"""
        if not choices:
            raise ValueError("候选项是空的")
        self._choices = tuple(choices)
        self._part = part
        index = {char: column for column, char in enumerate(characters)}
        ids = [[index.get(char, self._UNKNOWN) for char in choice] for choice in self._choices]
        count = len(ids)
        # 每一项展开成 空白 字 空白 字 … 空白，part 时前后各加一个「什么都行」；短的后面补空白，靠 _lengths 区分
        edge = 1 if part else 0
        states = 2 * max(len(choice) for choice in ids) + 1 + 2 * edge
        labels = np.full((count, states), blank)
        lengths = np.zeros(count, dtype=int)
        for row, choice in enumerate(ids):
            end = edge + 2 * len(choice) + 1
            labels[row, edge + 1 : end : 2] = choice
            if part:
                labels[row, 0] = labels[row, end] = self._ANYTHING
            lengths[row] = end + edge
        self._blank = blank
        self._labels = labels
        self._lengths = lengths
        self._char_counts = np.array([len(choice) for choice in ids])
        positions = np.arange(states)[None, :]
        self._valid = positions < lengths[:, None]
        # 哪些状态是候选项里的字
        self._is_char = self._valid & (positions % 2 != edge) & (labels != self._ANYTHING)
        # 可以跳过中间的空白、从两位前直接过来：这一位不是空白，并且和两位前的不一样
        self._can_skip = np.zeros((count, states), dtype=bool)
        self._can_skip[:, 2:] = (labels[:, 2:] != blank) & (labels[:, 2:] != labels[:, :-2])
        # 可以从前几个状态开始、停在最后几个状态上：平常是空白和字两个，part 时再加上「什么都行」
        self._ends = 2 + edge

    def best(self, probabilities: np.ndarray) -> str | None:
        """probabilities：模型对一行字的输出，每一行是一位、每一列是一个字的概率。
        返回对得上的候选项里分数最高的，哪一项都对不上返回 None。"""
        top = probabilities.argmax(axis=1)
        short = self._char_counts - self._read_count(top)
        different = short if self._part else np.abs(short)
        rows = np.flatnonzero(different <= self._MAX_DIFFERENT)
        if not len(rows):
            return None
        log_probabilities = np.log(np.maximum(probabilities, self._MIN_PROBABILITY))
        # 字表里没有的字：这一位有字的概率，减去最像的那个字的概率
        likeliest = np.delete(probabilities, self._blank, axis=1).max(axis=1)
        unknown = np.log(
            np.maximum(1 - probabilities[:, self._blank] - likeliest, self._MIN_PROBABILITY)
        )
        labels = self._labels[rows]
        known = np.where(labels >= 0, labels, self._blank)
        # 「什么都行」的状态概率是 1，对数是 0
        other = np.where(labels == self._ANYTHING, 0.0, unknown[:, None, None])
        emit = np.where(
            labels >= 0, log_probabilities[:, known], other
        )  # (位数, 项数, 展开后的长度)
        kept = self._missing(emit, top, rows) <= self._MAX_DIFFERENT
        if not kept.any():
            return None
        rows, emit = rows[kept], emit[:, kept]
        return self._choices[int(rows[np.argmax(self._scores(emit, rows))])]

    def _read_count(self, top: np.ndarray) -> int:
        """模型读出这一行有几个字。top：每一位概率最高的是哪一列；连着几位是同一个字只算一个，空白不算。"""
        is_char = top != self._blank
        is_char[1:] &= top[1:] != top[:-1]
        return int(is_char.sum())

    def _missing(self, emit: np.ndarray, top: np.ndarray, rows: np.ndarray) -> np.ndarray:
        """rows 这几项各有几个字不在这一行里。

        每一项按分数最高的走法对到这一行上（和 _scores 一样的走法，只是每一步取最好的一条，不是加起来），
        再从最后一位往回看每个字对到了哪几位：其中有一位模型读出来的就是它，这个字就在。
        字表里没有的字，对到的那几位里有一位读出来的不是空白就算在。
        """
        labels, lengths = self._labels[rows], self._lengths[rows]
        valid, can_skip, chars = self._valid[rows], self._can_skip[rows], self._is_char[rows]
        count, states = labels.shape
        one = np.full((count, 1), self._IMPOSSIBLE)
        two = np.full((count, 2), self._IMPOSSIBLE)
        score = np.full((count, states), self._IMPOSSIBLE)
        score[:, : self._ends] = emit[0, :, : self._ends]
        score = np.where(valid, score, self._IMPOSSIBLE)
        # 每一位、每个状态是从往前几个状态过来的：0 是原地，1 是前一个，2 是跳过中间的空白
        moves = np.zeros((len(emit), count, states), dtype=int)
        for step in range(1, len(emit)):
            options = np.stack(
                [
                    score,
                    np.concatenate([one, score[:, :-1]], axis=1),
                    np.where(
                        can_skip, np.concatenate([two, score[:, :-2]], axis=1), self._IMPOSSIBLE
                    ),
                ]
            )
            moves[step] = options.argmax(axis=0)
            score = np.where(valid, options.max(axis=0) + emit[step], self._IMPOSSIBLE)
        each = np.arange(count)
        # 停在最后几个状态里分数最高的那个上
        last = self._last(score, lengths)
        state = lengths - 1 - last.argmax(axis=0)
        found = np.zeros((count, states), dtype=bool)
        for step in range(len(emit) - 1, -1, -1):
            label = labels[each, state]
            is_char = chars[each, state] & (top[step] != self._blank)
            found[each, state] |= is_char & ((label < 0) | (label == top[step]))
            state = state - moves[step, each, state]
        char_counts = self._char_counts[rows]
        missing = char_counts - found.sum(axis=1)
        # 位数比字数还少、怎么走都对不上的，每个字都算不在
        impossible = np.isneginf(last.max(axis=0))
        return np.where(impossible, char_counts, missing)

    def _last(self, score: np.ndarray, lengths: np.ndarray) -> np.ndarray:
        """可以停的那几个状态各自的分数，一行一个状态，从最后一个往前排。"""
        each = np.arange(len(lengths))
        return np.stack([score[each, lengths - 1 - back] for back in range(self._ends)])

    def _scores(self, emit: np.ndarray, rows: np.ndarray) -> np.ndarray:
        """rows 这几项各自的对数概率（CTC 前向算法）。emit：每一位上、每一项展开后每个状态的对数概率。"""
        lengths, valid, can_skip = self._lengths[rows], self._valid[rows], self._can_skip[rows]
        count, states = valid.shape
        alpha = np.full((count, states), self._IMPOSSIBLE)
        alpha[:, : self._ends] = emit[0, :, : self._ends]
        alpha = np.where(valid, alpha, self._IMPOSSIBLE)
        one = np.full((count, 1), self._IMPOSSIBLE)
        two = np.full((count, 2), self._IMPOSSIBLE)
        for step in range(1, len(emit)):
            from_previous = np.concatenate([one, alpha[:, :-1]], axis=1)
            from_skip = np.where(
                can_skip, np.concatenate([two, alpha[:, :-2]], axis=1), self._IMPOSSIBLE
            )
            alpha = np.logaddexp(np.logaddexp(alpha, from_previous), from_skip) + emit[step]
            alpha = np.where(valid, alpha, self._IMPOSSIBLE)
        # 停在最后几个状态上都算
        return np.logaddexp.reduce(self._last(alpha, lengths), axis=0)

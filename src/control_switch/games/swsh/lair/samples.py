"""采样本：破解的机器跑脚本时，把要看画面的那一刻截图和内存读到的值一起存下来，当看画面的标准答案。

开关是 GameConfig.collect_samples。样本存在 runs/samples/swsh-lair/{kind}/{时间}.png，
答案存成同名的 .json。
"""

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path

from control_switch.actions import capture
from control_switch.verify import ImageChecker

from .session import LairSession


@dataclass(frozen=True)
class Sample:
    """存下来的一个样本：存的那张截图，和答案 .json 文件的位置。"""

    image: ImageChecker
    answer_path: Path


def folder(sw: LairSession, kind: str) -> Path:
    """这一类样本存放的目录，runs/samples/swsh-lair/{kind}/。"""
    return sw.config.root / "runs" / "samples" / "swsh-lair" / kind


def record(
    sw: LairSession, kind: str, answer: object, image: ImageChecker | None = None
) -> Sample | None:
    """collect_samples 开着时，截一张当前画面存成 {kind}/{时间}.png，answer 存成同名的 .json，返回存下的样本；
    关着什么都不做，返回 None。

    answer 要能转成 JSON。调用时画面要正好是看画面的人会看到的那一刻；
    已经截到那一刻的图就用 image 传进来，不再重新截。
    """
    if not sw.config.collect_samples:
        return None
    directory = folder(sw, kind)
    directory.mkdir(parents=True, exist_ok=True)
    stem = time.strftime("%Y%m%d-%H%M%S")
    image = image or capture(sw, f"样本 {kind}")
    image.save(str(directory / f"{stem}.png"))
    answer_path = directory / f"{stem}.json"
    answer_path.write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")
    logging.info(f"存了样本 {kind}：{directory / stem}.png")
    return Sample(image, answer_path)


def add_to_answer(sample: Sample, key: str, value: object) -> None:
    """给已经存下的样本的答案（JSON 对象）补一项：答案要等后面的读取才有时用。"""
    answer = json.loads(sample.answer_path.read_text(encoding="utf-8"))
    answer[key] = value
    sample.answer_path.write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")

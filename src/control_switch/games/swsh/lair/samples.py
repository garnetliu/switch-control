"""采样本：破解的机器跑脚本时，把要看画面的那一刻截图和内存读到的值一起存下来，当看画面的标准答案。

开关是 GameConfig.collect_samples。样本存在 runs/samples/swsh-lair/{kind}/{时间}.png，
答案存成同名的 .json。
"""

import json
import logging
import time

from control_switch.actions import capture

from .session import LairSession


def record(sw: LairSession, kind: str, answer: object) -> None:
    """collect_samples 开着时，截一张当前画面存成 {kind}/{时间}.png，answer 存成同名的 .json；关着什么都不做。

    answer 要能转成 JSON。调用时画面要正好是看画面的人会看到的那一刻。
    """
    if not sw.config.collect_samples:
        return
    folder = sw.config.root / "runs" / "samples" / "swsh-lair" / kind
    folder.mkdir(parents=True, exist_ok=True)
    stem = time.strftime("%Y%m%d-%H%M%S")
    capture(sw, f"样本 {kind}").save(str(folder / f"{stem}.png"))
    (folder / f"{stem}.json").write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")
    logging.info(f"存了样本 {kind}：{folder / stem}.png")

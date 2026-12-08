"""看画面认数据的几个模块共用的小函数。"""

import logging
import time

from control_switch.verify import ImageChecker

from .session import LairSession


def normalize(text: str) -> str:
    """去掉空白：OCR 在字之间有时多出空格。"""
    return "".join(text.split())


def save_screenshot(sw: LairSession, image: ImageChecker, folder_name: str) -> None:
    """把认不出的这张截图存到这台机器的日志目录（sw.log.directory）的 folder_name 里，之后能对着看。"""
    folder = sw.log.directory / folder_name
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{time.strftime('%Y%m%d-%H%M%S')}.jpg"
    image.save(str(path))
    logging.warning(f"截图存在 {path}")

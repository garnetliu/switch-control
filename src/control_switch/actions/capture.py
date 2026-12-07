"""截一张当前画面，记在内存里。"""

import time

import cv2

from control_switch.session import Frame, Session
from control_switch.verify import ImageChecker


def capture(sw: Session, what: str) -> ImageChecker:
    """截一张当前画面，记在内存里（sw.frames），不写文件。what 是这张图在看什么。

    出错时入口用 save_frames 把这一局记下的图都写进日志目录；
    没出错就在新的一局开始时用 sw.frames.clear() 丢掉。

    采集卡的帧是 1080p 的 BGR 数组，一张 6 MB，一秒能读几十张，原样记着一分钟就是十几 GB
    （真机上系统报过内存不足），所以压成 JPEG 再记；还只留最近 5000 张，等得再久内存也不会一直涨。
    """
    max_frames = 5000
    data = sw.screen.pixel_peek()
    image = ImageChecker(data)
    if not isinstance(data, bytes):
        ok, encoded = cv2.imencode(".jpg", data, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if not ok:
            raise ValueError("截图压成 JPEG 失败")
        data = encoded.tobytes()
    sw.frames.append(Frame(time.time(), sw.step, what, data, image.marks))
    del sw.frames[:-max_frames]
    return image

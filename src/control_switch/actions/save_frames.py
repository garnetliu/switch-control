"""出错时把这一局记下的截图都写进日志目录。"""

import logging
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from control_switch.session import Frame, Session


def save_frames(sw: Session) -> list[Path]:
    """把内存里这一局的截图按顺序写进 failed_dir/这一次的时间/，返回写下的文件。

    文件名是「序号-时分秒-步骤-在看什么」。这张图上检查过的区域画成框，框旁边写检查的说明；
    没检查过区域的 JPEG 字节原样写。
    """
    directory = sw.config.failed_dir / time.strftime("%Y%m%d-%H%M%S")
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for index, frame in enumerate(sw.frames):
        stamp = time.strftime("%H%M%S", time.localtime(frame.time))
        what = frame.what.replace("/", "_")
        path = directory / f"{index:04d}-{stamp}-{frame.step}-{what}.jpg"
        if isinstance(frame.data, bytes) and not frame.marks:
            path.write_bytes(frame.data)
        elif not cv2.imwrite(str(path), _draw_marks(frame)):
            raise OSError(f"无法写入图片：{path}")
        paths.append(path)
    logging.warning(f"这一局的 {len(paths)} 张截图存在 {directory}")
    return paths


def _draw_marks(frame: Frame) -> np.ndarray:
    """把截图上检查过的区域画成框，框旁边写上检查的说明，返回画好的图。

    同一个说明用同一种颜色，不同说明换颜色，文字和框同色。
    """
    if isinstance(frame.data, bytes):
        decoded = cv2.imdecode(np.frombuffer(frame.data, np.uint8), cv2.IMREAD_COLOR)
        if decoded is None:
            raise ValueError("截图解码失败")
        image = np.asarray(decoded)
    else:
        image = np.array(frame.data)
    height, width = image.shape[:2]
    # 字的大小是画面高度的 0.025（1080 行的画面上是 27 像素）
    font = _font(max(round(height * 0.025), 12))
    colors: dict[str, tuple[int, int, int]] = {}
    # 截图是 BGR，PIL 不管通道顺序，颜色也按 BGR 写
    canvas = Image.fromarray(image)
    draw = ImageDraw.Draw(canvas)
    for ((left, top), (right, bottom)), label in frame.marks:
        color = colors.setdefault(label, _COLORS[len(colors) % len(_COLORS)])
        box = (
            round(left * width),
            round(top * height),
            round(right * width),
            round(bottom * height),
        )
        draw.rectangle(box, outline=color, width=2)
        text_height = font.getbbox(label)[3]
        # 框上面放得下就写在框上面，放不下（框贴着画面顶边）写在框里面
        y = box[1] - text_height - 2 if box[1] - text_height - 2 >= 0 else box[1] + 2
        draw.text((box[0] + 2, y), label, fill=color, font=font)
    return np.asarray(canvas)


# 框和文字的颜色（BGR），按说明出现的顺序轮着用：红、绿、蓝、品红、橙、青、黄、紫
_COLORS = (
    (0, 0, 255),
    (0, 200, 0),
    (255, 64, 0),
    (255, 0, 255),
    (0, 140, 255),
    (255, 255, 0),
    (0, 255, 255),
    (200, 0, 128),
)
# 写说明用的中文字体，按顺序找第一个有的：macOS、Linux（Noto CJK）、Windows（微软雅黑）
_FONT_FILES = (
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "C:/Windows/Fonts/msyh.ttc",
)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """写说明用的字体；一个中文字体都找不到时用 PIL 自带的（中文会显示成方块）。"""
    for path in _FONT_FILES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size)

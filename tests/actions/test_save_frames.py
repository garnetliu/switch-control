"""control_switch.actions.save_frames：出错时把这一局的截图写进日志目录。"""

import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from control_switch.actions.capture import capture
from control_switch.actions.save_frames import FAILED_DIR, save_frames

IMAGES = Path(__file__).resolve().parents[1] / "images"
ROUTE = (IMAGES / "路线上的界面-要走哪条路.jpg").read_bytes()
RESEARCHER = (IMAGES / "研究员问换不换.jpg").read_bytes()

SessionFactory = Callable[..., Any]


def test_save_frames_writes_one_file_per_frame(make_session: SessionFactory) -> None:
    """写出的文件数和 frames 一样，内容和每一帧的图片字节一致，返回的路径就是这些文件。"""
    sw = make_session([ROUTE, RESEARCHER])
    capture(sw, "第一张")
    capture(sw, "第二张")
    paths = save_frames(sw)
    assert len(paths) == len(sw.frames) == 2
    assert [path.read_bytes() for path in paths] == [frame.data for frame in sw.frames]
    assert all(path.parent.parent == sw.log.directory / FAILED_DIR for path in paths)
    assert len(list((sw.log.directory / FAILED_DIR).rglob("*.jpg"))) == 2


def test_save_frames_names_files_by_index_time_step_and_what(make_session: SessionFactory) -> None:
    """文件名是「序号-时分秒-步骤-说明.jpg」，说明里的 / 换成了 _。"""
    sw = make_session([ROUTE])
    sw.step = "找路"
    capture(sw, "左/右")
    sw.step = "走路"
    capture(sw, "没有斜杠")
    paths = save_frames(sw)
    stamps = [time.strftime("%H%M%S", time.localtime(frame.time)) for frame in sw.frames]
    assert [path.name for path in paths] == [
        f"0000-{stamps[0]}-找路-左_右.jpg",
        f"0001-{stamps[1]}-走路-没有斜杠.jpg",
    ]
    assert re.fullmatch(r"\d{8}-\d{6}", paths[0].parent.name)


def test_save_frames_with_no_frames_writes_nothing(make_session: SessionFactory) -> None:
    """frames 是空的时返回空列表，不写文件。"""
    sw = make_session([ROUTE])
    assert save_frames(sw) == []
    assert list((sw.log.directory / FAILED_DIR).rglob("*.jpg")) == []

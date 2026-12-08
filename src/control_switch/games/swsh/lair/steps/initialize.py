import logging
import shutil

from control_switch.actions.save_frames import FAILED_DIR
from control_switch.games.swsh.lair.session import LairSession


def initialize(sw: LairSession) -> str:
    """脚本开始时清一次日志目录，返回下一步 "join"。

    只在脚本开始时跑一次。每一局都要做的准备（过掉科学家的对话、读极矿石和球、开新日志）在 join 开头。
    """
    _clean_logs(sw)
    return "join"


def _clean_logs(sw: LairSession) -> None:
    """清空这台机器的日志目录（sw.log.directory）里的文件夹，直接删除，不进回收站。

    留下 start（运行日志）和 failed（出错时存下的截图）。目录按机器分，别的机器的不动。
    """
    removed = 0
    for folder in sw.log.directory.iterdir():
        if not folder.is_dir() or folder.name in ("start", FAILED_DIR):
            continue
        removed += sum(1 for item in folder.rglob("*") if item.is_file())
        shutil.rmtree(folder)
    logging.info(f"清空 {sw.log.directory} 里的日志，删掉 {removed} 个文件")

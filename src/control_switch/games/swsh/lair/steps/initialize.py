import logging
import shutil

from control_switch.games.swsh.lair.session import LairSession


def initialize(sw: LairSession) -> str:
    """脚本开始时清一次日志目录，返回下一步 "join"。

    只在脚本开始时跑一次。每一局都要做的准备（过掉科学家的对话、读极矿石和球、开新日志）在 join 开头。
    """
    _clean_logs(sw)
    return "join"


def _clean_logs(sw: LairSession) -> None:
    """清空这个脚本的日志目录里这台机器的文件夹，直接删除，不进回收站。

    日志目录下每个文件夹里按机器名再分一层（见 LairSession.log_folder），只删自己机器名的那一层，
    别的机器的不动。留下 start（运行日志）和 failed（出错时存下的截图）。
    """
    removed = 0
    for path in sw.config.log_dir.iterdir():
        if not path.is_dir() or path.name in ("start", sw.config.failed_dir.name):
            continue
        folder = sw.log_folder(path.name)
        if folder.is_dir():
            removed += sum(1 for item in folder.rglob("*") if item.is_file())
            shutil.rmtree(folder)
    logging.info(f"清空 {sw.config.log_dir.name} 里 {sw.switch} 的日志，删掉 {removed} 个文件")

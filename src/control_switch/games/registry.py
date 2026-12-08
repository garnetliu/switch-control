"""脚本表：按「游戏/脚本」的名字找到脚本。"""

import importlib
from types import ModuleType

# 名字对应的模块。每个模块给出 STEPS（步骤表，从 initialize 开始跑）、SESSION（这个脚本的 Session 子类）、
# REQUIRES（需要的设备）、TITLE_IDS（能跑的游戏的 Title ID）
SCRIPTS = {
    "swsh/lair": "control_switch.games.swsh.lair",
    "swsh/lair-samples": "control_switch.games.swsh.lair.with_samples",
    "sv/outbreak": "control_switch.games.sv.outbreak",
    "sv/incubator": "control_switch.games.sv.incubator",
}


def check_script(name: str) -> None:
    """脚本表里没有这个名字就打印报错退出。只查名字，不导入脚本：入口在开日志之前先调它。"""
    if name not in SCRIPTS:
        raise SystemExit(f"没有「{name}」这个脚本，可以用的有：{'、'.join(SCRIPTS)}")


def load_script(name: str) -> ModuleType:
    """按名字导入脚本的模块。用到才导入，跑一个游戏的脚本不会加载另一个游戏的数据。"""
    check_script(name)
    return importlib.import_module(SCRIPTS[name])

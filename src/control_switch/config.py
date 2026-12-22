"""所有游戏共用的配置：路径、宝可梦的名字、.env 里外部服务的地址、等画面的计时。每个脚本的配置继承 BaseConfig。

只放几处都用、或者每个脚本可能要改的值；只有一处用的固定值写在用它的那个文件里。
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# ---- 路径 ----
# 仓库根目录
ROOT = Path(__file__).resolve().parents[2]
# 运行时生成的东西的根目录：机器的锁、每次运行（日志和失败时的截图在每次运行的目录里）
RUNS_ROOT = ROOT / "runs"
# 机器的锁文件的目录，一台机器一个 <机器名>.lock
LOCKS_ROOT = RUNS_ROOT / "locks"
# 机器配置文件的位置，每台电脑自己写，不进 git（示例是同目录的 switches.example.toml）
SWITCHES_FILE = Path(__file__).resolve().parent / "switches.toml"
# 全部宝可梦的简体中文名，按全国图鉴的编号排，# 开头的是说明
POKEMON_NAMES_FILE = Path(__file__).resolve().parent / "data" / "pokemon_names.txt"
# 这次运行的目录里记着脚本名、用哪几台机器和脚本自己的设置的文件
RUN_FILE = "main.toml"

# 外部服务的地址写在仓库根目录的 .env 里，已经有的环境变量不覆盖
load_dotenv(ROOT / ".env")


class BaseConfig:
    """所有游戏共用的配置。"""

    # ---- 外部服务 ----
    # PKHeX 服务的地址，服务用 docker/pkhex-reader 启动。.env 里不写是 None，用到 PKHeX 的脚本启动时报 EnvError
    pkhex_api_url = os.environ.get("PKHEX_API_URL") or None
    # Discord 频道的 Webhook 地址，出错时和刷到闪光时发通知。.env 里不写是 None，不发
    discord_webhook_url = os.environ.get("DISCORD_WEBHOOK_URL") or None

    # ---- 等画面 ----
    # 两次截图之间等几秒：采集卡一秒能截几十帧，不等会一帧接一帧地识别，白占 CPU。
    # 等多久、按键后多久补按写在各个画面类上
    capture_interval = 0.2

    # ---- 宝可梦的名字 ----
    # 全部宝可梦的简体中文名，各个游戏读宝可梦名字时从里面挑最像的一个
    pokemon_names = tuple(
        line
        for line in POKEMON_NAMES_FILE.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    )

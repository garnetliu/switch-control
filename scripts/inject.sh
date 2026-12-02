#!/bin/bash
# 给进了 RCM 的 Switch 注入 hekate。Switch 关机后再开机要跑一次。
#
# 用法：scripts/inject.sh   或   make inject
# 先让 Switch 进 RCM、用 USB 线连到 Mac。屏幕亮起进 hekate 后选 Launch → CFW - sysMMC。
# 换 hekate 版本：把新的 bin 放进 data/rcm/，改下面的 PAYLOAD。

set -euo pipefail

RCM_DIR="$(cd "$(dirname "$0")/../data/rcm" && pwd)"
NXBOOT="$RCM_DIR/nxboot"
PAYLOAD="$RCM_DIR/hekate_ctcaer_6.5.5.bin"

exec "$NXBOOT" "$PAYLOAD"

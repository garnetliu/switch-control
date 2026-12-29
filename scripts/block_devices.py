#!/usr/bin/env python3
"""禁止或恢复 DEVICES 里的设备联网，和路由器管理页面里加入、移出黑名单一样。

登录和凭据见 scripts/router.py。

用法：
  python3 scripts/block_devices.py block      # 禁止联网
  python3 scripts/block_devices.py unblock    # 恢复联网
"""

import argparse

from router import connect, query

# 配置：要禁止联网的设备，设备名 → MAC 地址。加减设备只改这里；设备在 Wi-Fi 设置里换了 MAC，也要跟着改
DEVICES = {
    "REDMI-Note-17-Pro": "36-8E-CA-9F-E5-DA",
    "iPad": "8A-9D-D0-D6-AE-24",
}


def set_blocked(base, stok, name, mac, blocked):
    """禁止或恢复一台设备联网，路由器报错时退出。"""
    para = {"blocked": "1", "origin_hostname": name} if blocked else {"blocked": "0"}
    body = {
        "host_management": {"table": "host_info", "filter": [{"mac": mac}], "para": para},
        "method": "set",
    }
    result = query(base, stok, body)
    if result.get("error_code") != 0:
        raise SystemExit(f"{name} 设置失败：{result}")


def blocked_macs(base, stok):
    """路由器里现在禁止联网的设备的 MAC。"""
    body = {
        "host_management": {"table": "host_info", "filter": [{"blocked": "1"}]},
        "method": "get",
    }
    result = query(base, stok, body)
    if result.get("error_code") != 0:
        raise SystemExit(f"读黑名单失败：{result}")
    rows = result["host_management"].get("host_info", [])
    return {host["mac"] for row in rows for host in row.values()}


def main():
    parser = argparse.ArgumentParser(description="禁止或恢复 DEVICES 里的设备联网")
    parser.add_argument("action", choices=("block", "unblock"), help="block 禁止，unblock 恢复")
    blocked = parser.parse_args().action == "block"

    base, stok = connect()
    for name, mac in DEVICES.items():
        set_blocked(base, stok, name, mac, blocked)

    # 再读一次，确认路由器真的改了
    now = blocked_macs(base, stok)
    for name, mac in DEVICES.items():
        print(f"{name}：{'已禁止联网' if mac in now else '可以联网'}")
    if any((mac in now) != blocked for mac in DEVICES.values()):
        raise SystemExit("有设备没改成功")


if __name__ == "__main__":
    main()

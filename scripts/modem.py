#!/usr/bin/env python3
"""中国电信智能网关（LuCI 固件）登录 + 端口映射工具。

适配天翼网关这类 /cgi-bin/luci 的 LuCI 固件（如 TL 的电信定制光猫）。
凭据从项目 .env 读（MODEM_URL / MODEM_USER / MODEM_PASSWORD）。

登录原理（密码明文表单提交）：
  1. POST /cgi-bin/luci  body: username=<用户>&psd=<密码>  -> Set-Cookie: sysauth
  2. CSRF token 在登录后任意管理页 HTML 里：token: '<hex>'
  3. 端口映射增删：POST /cgi-bin/luci/admin/settings/pmSetSingle
       body: token, op=add|del, srvname, client, protocol=UDP|TCP, exPort, inPort

用法：
  python3 scripts/modem.py                       # 登录，打印现有端口映射
  python3 scripts/modem.py --token               # 只登录，打印 sysauth 和 token
  python3 scripts/modem.py add <名字> <内网IP> <UDP|TCP> <外部端口> <内部端口>
  python3 scripts/modem.py del <名字> <内网IP> <UDP|TCP> <外部端口> <内部端口>
"""

import http.cookiejar
import os
import re
import sys
import urllib.parse
import urllib.request

BASE_DEFAULT = "http://192.168.1.1"


def load_env():
    env = {}
    path = os.path.join(os.path.dirname(__file__), "..", ".env")
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return env


def make_opener():
    # 绕开系统代理，直连光猫
    for k in ("http_proxy", "https_proxy", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        os.environ.pop(k, None)
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(jar),
        urllib.request.ProxyHandler({}),
    )


def _req(opener, base, path, data=None, timeout=10):
    url = base + path
    body = None
    headers = {"Referer": base + "/cgi-bin/luci/"}
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(
        url, data=body, headers=headers, method="POST" if data is not None else "GET"
    )
    with opener.open(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def login(opener, base, user, pwd):
    _req(opener, base, "/cgi-bin/luci", {"username": user, "psd": pwd})
    # 登录后抓 CSRF token
    html = _req(opener, base, "/cgi-bin/luci/admin/settings/portmap_config")
    m = re.search(r"token:\s*'([0-9a-fA-F]+)'", html)
    if not m:
        raise SystemExit("登录失败或未拿到 token（检查账号密码）")
    return m.group(1)


def list_portmap(opener, base):
    return _req(opener, base, "/cgi-bin/luci/admin/settings/pmDisplay")


def set_portmap(opener, base, token, op, srvname, client, protocol, ex_port, in_port):
    data = {
        "token": token,
        "op": op,
        "srvname": srvname,
        "client": client,
        "protocol": protocol.upper(),
        "exPort": str(ex_port),
        "inPort": str(in_port),
    }
    return _req(opener, base, "/cgi-bin/luci/admin/settings/pmSetSingle", data)


def main():
    env = load_env()
    base = os.environ.get("MODEM_URL", env.get("MODEM_URL", BASE_DEFAULT)).rstrip("/")
    user = os.environ.get("MODEM_USER", env.get("MODEM_USER", "useradmin"))
    pwd = os.environ.get("MODEM_PASSWORD", env.get("MODEM_PASSWORD"))
    if not pwd:
        raise SystemExit("缺少 MODEM_PASSWORD（.env 或环境变量）")

    opener = make_opener()
    token = login(opener, base, user, pwd)

    args = sys.argv[1:]
    if "--token" in args:
        print("token:", token)
        return

    if args and args[0] in ("add", "del"):
        if len(args) != 6:
            raise SystemExit(
                "用法: modem.py add|del <名字> <内网IP> <UDP|TCP> <外部端口> <内部端口>"
            )
        _, srvname, client, protocol, ex_port, in_port = args
        print(
            set_portmap(opener, base, token, args[0], srvname, client, protocol, ex_port, in_port)
        )
        print("== 当前端口映射 ==")
        print(list_portmap(opener, base))
        return

    print("== 当前端口映射 ==")
    print(list_portmap(opener, base))


if __name__ == "__main__":
    main()

# living 这台 Switch 上装的自制软件

2026-12-01 按 SD 卡上的目录整理。相册（hbmenu）里实际显示的名字可能略有不同。

## 相册里能打开的（`switch/` 下，29 个）

| 类别 | 软件 | 用途 |
|---|---|---|
| 安装和导出游戏 | DBI | 安装游戏和 DLC，带 MTP、网络安装、只读的 HTTP 文件服务 |
| | Awoo-Installer | 安装游戏 |
| | Goldleaf | 安装游戏、管理文件 |
| | nxdumptool | 导出游戏和 DLC |
| 存档备份 | JKSV | 备份、还原存档 |
| | Checkpoint | 备份、还原存档 |
| 文件和传输 | Ftpd | FTP 服务，能读写整张 SD 卡 |
| | haze | USB 文件传输 |
| | sphaira | 另一个主菜单，带文件管理 |
| 金手指 | EdiZon | 金手指、存档编辑 |
| 系统工具 | daybreak | 升级系统 |
| | aio-switch-updater | 更新破解组件 |
| | HekateToolbox | Hekate 的设置 |
| | reboot_to_payload | 重启到 payload |
| | Safe_Reboot_Shutdown | 安全重启、关机 |
| | Haku33 | 清理系统 |
| | Linkalho | 关联账号 |
| | Switch-time | 改系统时间 |
| | Tencent-switcher-gui | 国行、国际版切换 |
| | Switch_90DNS_tester | 检测屏蔽任天堂服务器有没有生效 |
| 主题和模组 | NXThemesInstaller | 装主题 |
| | SimpleModManager | 管理游戏模组 |
| | SimpleModDownloader | 下载游戏模组 |
| | ReverseNX-Tool | 切换掌机、底座模式的画质 |
| 其它 | Appstore | 自制软件商店 |
| | Moonlight | 串流电脑游戏 |
| | Switchfin | 看 Jellyfin 的视频 |
| | wiliwili | B 站客户端 |
| | NX-Activity-Log | 游玩时间记录 |

## 后台常驻的模块（`atmosphere/contents/` 下，开机自动运行，没有图标）

| 编号 | 模块 | 用途 |
|---|---|---|
| `420000000000000B` | sys-patch | 签名补丁，让安装的游戏和 DLC 能运行 |
| `430000000000000B` | usb-botbase（Koi-3088 版） | 电脑控制 Switch：按键、截图、读写内存 |

usb-botbase 走 USB 还是 Wi-Fi 由同目录下的 `config.cfg` 决定，内容是 `usb` 或 `wifi`，改完要重启。
文件里不能有回车符（`\r`）：它读到 `\n` 为止再和 `wifi` 比较，多一个 `\r` 就当成 USB 了。

## 没装的

悬浮窗插件（按组合键呼出的，比如 Tesla 菜单、Status Monitor）一个都没装，`switch/.overlays` 是空的。

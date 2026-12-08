@AGENTS.md

## 电脑和连接

三台电脑在同一个 Tailscale 网络里，互相连一律用 IP（MagicDNS 不生效）。这份说明三台上都会用，先用 `hostname` 看当前是哪一台。

| 叫法 | 电脑名 | Tailscale IP | 用户 | 项目目录 |
|---|---|---|---|---|
| intel | EVANGELION-01（Intel i9 MacBook） | 100.93.61.7 | garnetliu | `~/projects/switch-control` |
| M1 | 57-PC-NB-0075（Apple M1） | 100.94.189.3 | garnet | `~/projects/control-switch`（目录名和另外两台不一样） |
| mini | 57block的Mac mini M2（M2 Pro） | 100.100.56.35 | garnet | `~/projects/switch-control` |

连接：

- 连 M1：`ssh garnet@100.94.189.3`，用户名 garnetliu 登不上
- 连 mini：`ssh garnet@100.100.56.35`；intel 上可以直接 `ssh mac-mini-m2`（`~/.ssh/config` 里写好了用户和密钥 `~/.ssh/garnetliu-57b`）
- 连 intel：`ssh garnetliu@100.93.61.7`

用途：

- M1 接着 Switch（lite 用采集卡 + 串口单片机，living 用 botbase），脚本都在它上面跑（`make start script=... switch=lite|living`）。M1 上没有 tmux
- mini 上是一份旧代码，没有在跑脚本

同步代码到 M1：M1 连不上 GitHub，从 intel `git push --no-verify` 到 M1 仓库的一个临时分支，再在 M1 上 `git merge --ff-only`。M1 上 `uv sync` 之后 cv2 坏了就跑 `uv sync --reinstall-package opencv-python`。

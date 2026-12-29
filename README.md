# control-switch

用电脑控制 Switch，自动刷闪光宝可梦。现在有四个脚本：

| 脚本 | 游戏 | 做什么 | 要不要读内存 |
|---|---|---|---|
| `restart_game` | 都可以 | 重启游戏，按 A 进到存档为止 | 不要 |
| `sv_outbreak` | 《宝可梦 朱/紫》 | 刷大量出现里的闪光宝可梦 | 要 |
| `sv_incubator` | 《宝可梦 朱/紫》 | 孵蛋刷闪光 | 不要 |
| `swsh_max_lair` | 《宝可梦 剑/盾》 | 刷极巨大冒险里的闪光，可以几台机器组队 | 可有可无 |

每个脚本开始前要准备什么、`main.toml` 怎么填，见下面「脚本」。

破解的 Switch 装 usb-botbase（USB 连接）或 sys-botbase（WiFi 连接，TCP 6000），可以取图、按键、读内存。没破解的用采集卡取图、单片机按键，不能读内存。

## 安装

以下步骤在 macOS 上操作。

### 第 1 步：在 Switch 上装 botbase（可选）

只有破解的 Switch 要用 botbase 取图、按键、读内存时才做。没破解的跳过，用采集卡和单片机，见下面的「采集卡」和「用单片机按键」。

Switch 要先装好大气层，再按连接方式装一种：

- USB 线连接：装 usb-botbase。
- WiFi 连接：装 sys-botbase，Switch 和电脑要在同一个局域网里。

WiFi 连接的限制：

- Switch 进入本地通信时会断开 WiFi，botbase 也就断了，取图、按键、读内存都用不了。换成网线也一样会断。
- 《宝可梦 剑/盾》打开后就会开启本地通信，所以跑 `swsh_max_lair` 的破解机要用 USB 连接。
- 取图慢，会导致流程不稳定：实测 WiFi 取一张图平均 0.62 秒，最慢 1.94 秒，USB 约 0.1 秒。脚本靠截图判断画面，取图慢了会错过画面、按键不及时。

### 第 2 步：安装 uv 和 Docker

uv 用来装 Python 和依赖，Docker 用来跑 PKHeX 服务。已经装过的跳过。

```bash
brew install uv
brew install --cask docker
```

装完打开一次 Docker Desktop，让它在后台运行。

### 第 3 步：下载代码，安装依赖

```bash
git clone git@github.com:garnetliu/switch-control.git
cd switch-control
uv sync
```

`uv sync` 会自己装好 Python 3.12 以上的版本和全部依赖。

想在一个终端里分格子看每台机器的日志，再装 tmux（不装也能跑，日志只写进文件）：

```bash
brew install tmux
```

### 第 4 步：写机器配置

把 `src/control_switch/switches.example.toml` 复制成同目录的 `switches.toml`（这个文件不进 git，每台电脑一份），里面每种接法都有注释掉的例子。照自己的接法取消注释一节 `[switch.名字]`，名字自己起，在 `main.toml` 的 `team` 里用这个名字指定机器。各项的意思见下面「机器配置」。

```bash
cp src/control_switch/switches.example.toml src/control_switch/switches.toml
open -e src/control_switch/switches.toml
```

要跑 `sv_outbreak`、或者要收 Discord 通知的，再复制一份 `.env`。要收通知的填 `DISCORD_WEBHOOK_URL`：

```bash
cp .env.example .env
open -e .env
```

### 第 5 步：找 Switch 的 ip（可选）

只有 WiFi 连接要做，USB 连接和没破解的跳过。

机器那一节写好 `mac` 之后：

```bash
/usr/bin/python3 scripts/find_switch.py aa:bb:cc:dd:ee:ff
```

参数是这台机器的 `mac`。找到后打印 ip，再 ping 一下打印延迟，把 ip 填进这台的 `ip`。要用系统自带的 `/usr/bin/python3` 跑，macOS 上只有它读得到 ARP 表。

### 第 6 步：启动 PKHeX 服务（可选）

只有跑 `sv_outbreak` 要做，它用 PKHeX 服务解析从内存读到的存档数据。别的脚本不用，跳过。

```bash
docker compose -f docker/pkhex-reader/compose.yaml up -d --build
```

服务地址是 `http://127.0.0.1:8787`，`.env` 里的 `PKHEX_API_URL` 要写它，不写启动时会报错。服务在别的机器或端口上时改成那个地址。接口说明见 `docker/pkhex-reader/API.md`。

### 第 7 步：开始运行

先建一次运行，`script` 是脚本名，`name` 自己起，不能和已有的重名：

```bash
make take script=swsh_max_lair name=test
```

它会建好 `runs/swsh_max_lair/test/main.toml`。打开这个文件，在 `team` 里写用哪几台机器，再照里面的注释填这个脚本的设置：

```toml
team = ["living"]
```

在 Switch 上打开游戏，按下面「脚本」里写的准备好，然后启动：

```bash
make start name=test
```

- 装了 tmux 时会进到 tmux 里，最上面一格是主程序，下面每台机器一格日志。按 `Ctrl+B` 再按 `D` 退出查看，脚本在后台接着跑；再运行一次 `make start name=test` 就能连回去看。
- 在主程序那一格按 `Ctrl+C` 停止，所有机器都会停下。
- 一台机器出错时，所有机器都会停下，并发 Discord 通知。
- 同一台机器同时只能给一次运行用，已经被占着时报错退出。用不同机器的几次运行可以同时跑。
- 停了以后要接着跑，用同一个名字再 `make start`，不用重新 `make take`。

## 脚本

### `restart_game`

游戏要开着，停在游戏里或者 HOME 菜单都可以。关掉游戏重新打开，一直按 A 到开场画面变黑。`main.toml` 只填 `team`。

极巨大冒险途中重启，下次和研究员说话要付极矿石罚款。

### `sv_outbreak`

开始前：

- 游戏版本 4.0.0，机器能读内存，PKHeX 服务开着。
- 人在野外，站在要刷的大量出现那里。脚本不会移动人的位置。
- 包包里有做三明治的材料。

| `main.toml` 的项 | 写什么 |
|---|---|
| `region` | 哪张地图：`paldea`（帕底亚）、`kitakami`（北上乡）、`blueberry`（蓝莓学园） |
| `sandwich_power` | 三明治的食力：`遭遇力`、`大大力`、`小小力` 里的一种 |
| `sandwich_type` | 三明治的属性，和要刷的宝可梦一样 |

| 步骤 | 做什么 |
|---|---|
| `initialize` | 存档，看这张地图的大量出现的击败数，不够 60 的重启游戏改成 64 |
| `sandwich` | 开野餐做三明治吃掉 |
| `check` | 存档后读身边的宝可梦。没有闪光就开收一次野餐，让它们重新生成，再来一次；三明治吃了 28 分钟后重新做 |

刷到闪光后，把地图上的目的地标记设在它的位置，存档，发通知，然后停下，要自己去抓。

### `sv_incubator`

开始前：

- 人在零区里的野外。
- 队伍第 1 只是百变怪，第 2 只是亲代，后面 4 格空着。
- 盒子按顺序准备连着的三个，打开盒子时停在第一个：
  1. 第 1 行第 1 格放一只特性是火焰之躯的宝可梦，它右边一格空着。
  2. 用来放蛋，要空着。**这个盒子里的宝可梦会被放生，不要放别的。**
  3. 用来放孵出来要留下的，留出空位。
- 包包里有生菜和秘传：甜味料，每次拿蛋做一个三明治，用两份甜味料。

| `main.toml` 的项 | 写什么 |
|---|---|
| `iv_target` | 要的个体，6 个判定词，顺序是 HP、攻击、防御、特攻、特防、速度。可以写的词见文件里的注释 |
| `nature_target` | 要的性格，空的是不管 |
| `ability_target` | 要的特性，空的是不管 |

| 步骤 | 做什么 |
|---|---|
| `initialize` | 打开盒子，看队伍和蛋的情况，决定从哪一步接着做 |
| `fetch` | 野餐，做三明治，拿满 30 个蛋 |
| `hatch` | 飞到零之大门，一列一列地孵 |
| `release` | 孵出来的比亲代好就换亲代，闪光留下并发通知，其余的放生或者重启游戏回到上次存档 |

一直循环，按 `Ctrl+C` 才停。

### `swsh_max_lair`

开始前：站在极巨大冒险的研究员面前。上一次停在打首领、选要带走的宝可梦的画面时，也能接着跑。

| `main.toml` 的项 | 写什么 |
|---|---|
| `team` | 写几台就是几台一起组队，第一台是房主，最多 4 台，多写的不用。队伍不满 4 个的由电脑队友补上 |
| `humans` | 等几个真人加入队伍，不写或者写 `0` 是不等；加上 `team` 里的机器超过 4 个时，只等到满 4 个。最多等 100 秒，没等到的由电脑队友补上 |
| `connection` | `local` 本地连接，`online` 互联网。破解的机器不能联网，只能用 `local` |
| `boss` | 打哪只首领，写中文名；空的是选「不指定」 |
| `[machines.机器名]` | 这台机器有多少极矿石、用什么球、还有几个。可以不填；要填就把 `xxxx` 换成机器名，一台写一段 |

| 步骤 | 做什么 |
|---|---|
| `initialize` | 看停在哪个画面，决定从哪一步开始 |
| `join` | 选首领，组队，选首发，读路线图 |
| `path` | 走岔路口，处理路上的研究员、背包客、树果 |
| `battle` | 战斗 |
| `catch` | 抓宝可梦，决定换不换 |
| `select_pokemon` | 查闪光，有就带走，没有就不带，发战报，决定下一局用不用 keep path |

接着打下一局。选的是「不指定」时只打一局；有一台一局里出了不止一只闪光时也会停下，等人自己选。

能读内存的机器按 seed 算首发和路线，不能读的看画面算。

什么时候用 keep path（保留路线图再打一次）写在 `src/control_switch/games/swsh/max_lair/config.py`。

真机上出过的问题见 `docs/记录-大冒险-真机跑出的问题和修复.md`，要做还没做的见 `docs/记录-大冒险-优化和功能列表.md`。

## 命令

命令都写在 `Makefile` 里。

| 命令 | 作用 |
|---|---|
| `make take script=… name=…` | 建一次运行，写好 `main.toml` 等你填 |
| `make start name=…` | 启动建好的一次运行 |
| `make view switch=…` | 开一个窗口看这台机器采集卡的画面，在窗口里按 `q` 关掉 |
| `make inject` | 给进了 RCM 的 Switch 注入 hekate，Switch 关机后再开机要跑一次 |
| `make format` | 格式化代码 |
| `make lint` | 检查代码写法和目录之间的引用方向 |
| `make typecheck` | 类型检查 |

`make test`、`make test-integration`、`make coverage` 现在用不了：旧的测试已经删了，新的还没写。

## 机器配置

写在 `src/control_switch/switches.toml`，在 `src/control_switch/clients/device/device.py` 里读。每台 Switch 一节 `[switch.名字]`。写了不在可选值里的值或者不认识的项，启动时报错退出并说明可以写什么。

| 项 | 可以写 | 不写时 | 作用 |
|---|---|---|---|
| `connection` | `usb`、`wifi` | `wifi` | botbase 用 USB（usb-botbase）还是 WiFi（sys-botbase）连 Switch。取图、按键、内存里写了 `botbase` 的共用这一个连接 |
| `mac` | MAC 地址 | 无 | Switch 的 MAC 地址（Switch 上「设置 → 互联网 → 互联网设置」里看），`scripts/find_switch.py` 用它在局域网里找 ip |
| `ip` | ip 地址 | 无 | WiFi 连接时 Switch 的 ip，可以用 `scripts/find_switch.py` 找。WiFi 连接没写会报错 |
| `port` | 整数 | 无 | WiFi 连接时 sys-botbase 的端口，一般是 `6000`。WiFi 连接没写会报错 |
| `screen` | `botbase`、`capture` | `botbase` | 用什么取图：botbase 或采集卡（见「采集卡」） |
| `controller` | `botbase`、`serial` | `botbase` | 用什么按键：botbase 或单片机（见「用单片机按键」） |
| `memory` | `botbase`、`none` | `botbase` | 用什么读写内存；`none` 是不读写，这时不能跑 `sv_outbreak` |
| `capture_device` | 不小于 0 的整数 | `0` | `screen = "capture"` 时采集卡在 OpenCV 里的序号 |
| `serial_port` | 串口路径 | 无 | `controller = "serial"` 时单片机的串口，例如 `/dev/cu.usbserial-xxxx`，这时必须写 |
| `serial_baud` | 整数 | `9600` | 单片机串口的波特率 |

同时跑两台时，最多只能有一台用 USB 连 botbase：usb-botbase 只会连第一个找到的 USB 设备。

`.env` 里只有三项，`.env.example` 是模板：

| 变量 | 不写时 | 作用 |
|---|---|---|
| `DISCORD_WEBHOOK_URL` | 不发通知 | Discord 频道的 Webhook，发极巨大冒险的战报、刷到闪光和出错的通知 |
| `DISCORD_LINK_CODE_WEBHOOK_URL` | 不发密码 | Discord 频道的 Webhook，极巨大冒险等真人加入（`humans` 大于 0）时，每局开好房间后发组队密码 |
| `PKHEX_API_URL` | `sv_outbreak` 启动时报错 | PKHeX 服务的地址，在本机启动的是 `http://127.0.0.1:8787` |

## 采集卡

没破解的 Switch 也能用采集卡取图，画面原样 1920×1080，不缩小。接法：Switch 插在底座上，底座的 HDMI 接采集卡，采集卡的 USB 插电脑。这台机器写：

```toml
screen = "capture"
capture_device = 0   # 采集卡的序号，不写是 0
```

序号由系统排，插着采集卡时一般是 0，有 OBS 虚拟摄像头之类的设备时可能会变，插拔设备后也可能变。要给终端摄像头权限（系统设置 → 隐私与安全性 → 摄像头）。没破解的 Switch 连不了 botbase，要同时写 `controller = "serial"`、`memory = "none"`，这时不会去连 botbase。

同一张采集卡可以几个程序同时取画面：`make view switch=…` 开着看画面时，脚本照样能取图，互不影响（2026-12-02 在 lite 上实测）。

常见报错：

| 报错 | 意思 |
|---|---|
| `取图：采集卡打不开` | 采集卡没插好，或者 `capture_device` 的序号不对 |
| `取图：采集卡打开了但读不到画面` | 终端没有摄像头权限 |
| 日志警告 `采集卡的画面是 … 不是 1920×1080` | 序号可能指到了别的摄像头，换个 `capture_device` |

## 用单片机按键

`controller = "serial"` 时，按键由单片机（伊机控固件）发出，没破解的 Switch 也能按。取图、内存不变。

- 单片机的 USB 插 Switch 底座，系统会把它认成手柄。
- TTL 的 TXD 接单片机 1 号口，RXD 接 0 号口，GND 接 GND，TTL 的 USB 插电脑。
- 这台机器写 `controller = "serial"` 和 `serial_port = "/dev/cu.usbserial-xxxx"`（`ls /dev/cu.usbserial-*` 查）。波特率不写是 9600，只有换了固件才要写 `serial_baud`。

| 报错 | 意思 |
|---|---|
| `… 的 controller 是 serial，要写 serial_port` | 没写串口路径 |
| `按键：串口 … 打不开` | 路径写错、TTL 没插好，或者串口被别的程序占着 |
| `按键：单片机没有回应` | 串口打开了但单片机不回话：检查 TTL 的接线（TXD、RXD 有没有接反）、单片机有没有通电、波特率对不对 |
| `单片机回 FE` | 单片机还在跑里面存的脚本。启动时会先发停止命令，运行中出现说明单片机重启过 |

## 启动时的检查

启动后每台机器依次做这些检查，没通过就写进日志、停下所有机器、发通知：

| 报错 | 意思 |
|---|---|
| `没有 …/switches.toml`、`… 里没有 [switch.名字]` | 没写机器配置，或者 `team` 里的名字和 `switches.toml` 里的不一样 |
| `机器 … 已经被别的运行占着` | 另一次运行正在用这台机器，先停掉它 |
| `取图、按键、内存：botbase（…）连接失败` | 连不上 Switch，前面写的是用 botbase 的那几样 |
| `… 要内存，switches.toml 里 [switch.名字] 没有` | 脚本要读内存，这台机器的 `memory` 不能是 `none` |
| `按键：按 HOME …，画面没有变化` | 按键没有送到，或者取图和按键接的不是同一台 Switch |
| `没有打开游戏，先打开游戏再跑` | HOME 菜单上没有正在运行的游戏 |

`main.toml` 写错、`.env` 缺了要写的项，在终端直接报错退出。

## 日志和截图

都在这次运行的目录里，不进 git：

```
runs/
├── locks/                    机器的锁，防止两次运行同时用一台
└── <脚本>/<名字>/
    ├── main.toml             这次运行的设置，和脚本自己记的、下次启动还要用的数据
    └── <机器名>/
        ├── logs/             每次启动一个日志文件，latest.log 是最新的那个
        ├── failed/           出错时的截图，最后一张画着检查过的区域
        ├── screenshots/      等画面时截到的图
        ├── shiny/            极巨大冒险抓到的闪光的截图
        └── results/          极巨大冒险每局抓到的最后一只的截图
```

## 目录

```
src/control_switch/
├── __main__.py                命令行入口：take 建一次运行，run 启动
├── games/                     每个游戏、每个脚本自己的东西
│   ├── script.py              基类 Script：每台机器一条线程，开关设备，出错时停下所有机器
│   ├── restart_game/          重启游戏
│   ├── sv/                    《宝可梦 朱/紫》，两个脚本共用的流程和画面也在这里
│   │   ├── outbreak/          大量出现刷闪
│   │   └── incubator/         孵蛋刷闪
│   └── swsh/                  《宝可梦 剑/盾》，data/ 是宝可梦、招式、路线的数据和图标
│       └── max_lair/          极巨大冒险刷闪
├── flows/                     所有游戏通用的流程：一边按键一边等画面
├── session.py                 一次运行的状态：配置、main.toml、叫停的信号
├── screens/                   Switch 系统的画面，一个画面一个类，只判断不按键
├── clients/                   设备、截图、文字识别、日志、Discord、PKHeX
│   └── device/                采集卡、单片机、botbase
├── data/                      文字识别的模型、全部宝可梦的中文名
├── config.py                  所有脚本共用的配置和路径
├── types.py                   共用的类型
└── switches.example.toml      机器配置的示例

scripts/                       单独运行的脚本：找 Switch、看采集卡画面、注入 hekate、路由器查询、测速
docs/                          实测记录、问题记录
docker/                        PKHeX 服务的容器
data/                          接线图、注入 hekate 用的文件
```

上层可以引用下层，反过来不行，`make lint` 会检查：

```
__main__ → games → flows → session → screens → clients → config → types
```

每个脚本的目录里也按同样的规则分，最上面是 `script.py`。

## 加脚本

1. 在 `games/<游戏>/<脚本>/` 下写 `script.py`，继承 `Script`，写上 `NAME`（脚本名）、`REQUIRES`（要不要操作、看图、内存）、`session_class()`、`switch_class()`、`run_machine()`。
2. 在 `games/__init__.py` 里导出，在 `__main__.py` 的 `_SCRIPTS` 里加一行。
3. 在 `pyproject.toml` 第二条分层规则的 `containers` 里加上这个目录。

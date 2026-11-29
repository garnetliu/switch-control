# 实测：单片机连上 Switch 的条件，和存在单片机里的脚本

2026-11-29，单片机（UNO R3 的 16U2，伊机控 v7）插在没破解那台 Switch 的底座上，游戏是朱紫。
串口 `/dev/cu.usbserial-2021240`，9600 波特率。画面用采集卡看。

## 插上就乱按

原因：单片机里存着以前烧的脚本，设成了上电自动运行。

- 插上后发一个空的按键报文，单片机回 `FE`（脚本在跑，不收按键）；发停脚本 `A5 84` 回 `83`，之后报文回 `FF`，画面上也不再乱按。
- 固件里插上 USB 就会启动脚本：`HID.c` 的 `EVENT_USB_Device_Connect` 调 `Device_Connected()`，
  `Common.h` 里 `#define Device_Connected EasyCon_script_auto_start`，
  `EasyCon.c` 里只要脚本第 2 个字节最高位是 0（`auto_run`）就 `EasyCon_script_start()`。
- 程序连上单片机时会先停脚本（`src/control_switch/device/serial_pad.py` 的 `open_serial_pad`），
  所以只有程序没连着的时候才会乱按。

## 回 FF 不代表 Switch 收到了

单片机从串口收到按键报文就回 `FF`，不管 USB 那边怎么样（`EasyCon.c` 的 `EasyCon_serial_task`）。
固件只有在 Switch 把它枚举配置好以后才往 Switch 发报文，没配置好就丢掉
（`HID.c` 的 `Report_Task` 开头：`if (USB_DeviceState != DEVICE_STATE_Configured) return;`）。

所以判断按键有没有送到，只能看画面。

## 怎么才能连上

| 做法 | 结果 |
|---|---|
| 清空单片机里的脚本后，不重插，发 A、L+R、A | 都回 `FF`，Switch 没反应 |
| 进「手柄与感应器 → 更改握法/顺序」，重插单片机，发 L+R、A | 连上 |
| 在游戏里重插，发一下 B | 连上（那次 1 号位应该是空的） |
| 在游戏里重插，发 HOME、B、B，每下都截图 | 都没反应，游戏主菜单一直开着 |
| 烧了「插上等 2 秒再按 5 次 B」的脚本，游戏里重插 | 3 分钟内画面没变，08:45:42 起画面自动调暗（Switch 一直没收到操作） |
| 烧了「插上等 2 秒再按 10 次右摇杆按下」的脚本，重插 | 10:15:05 插上，10:15:39 按 HOME 画面立刻切到 HOME 菜单，说明这之前已经连上 |

文档里的说法：

- 有线手柄插上后要有一次新的按下才会连上，插上前就按住的不算
  （[Switch-Fightstick issue #10](https://github.com/progmem/Switch-Fightstick/issues/10)）。
- 单人游戏里 1 号位已经有手柄时，其他手柄连不上，要先断开那个手柄或回到系统菜单
  （[PokemonAutomation 手柄说明](https://github.com/PokemonAutomation/pokemonautomation.github.io/blob/main/docs/SetupGuide/ControllerGuide.md)）。
  进握法界面会断开所有外接手柄，这时插上的一定是 1 号
  （[PokemonAutomation 握法界面](https://github.com/PokemonAutomation/Microcontroller/blob/master/Wiki/Programs/NintendoSwitch/ChangeGripOrderMenu.md)）。
  原文说的是剑盾，朱紫是不是一样没找到出处。
- 拔插后开头几个键可能丢，伊机控建议脚本开头先按 10 次右摇杆按下、每次隔 500 ms 来「激活 USB」
  （[伊机控使用教程](https://github.com/EasyConNS/EasyCon/wiki/伊机控EasyCon使用教程)）。
- 单片机在系统里是 0f0d:0092（HORI 的厂商号），Switch 当它是 HORI 有线手柄，
  「Pro 手柄有线通信」这个设置管的是官方 Pro 手柄，跟它无关。

游戏里重插按 HOME、B、B 都没连上，按上面 1 号位的规则，可能是当时 1 号位被别的手柄占了，没有验证。

## 现在单片机里存的脚本

插上自动运行：等 2 秒，然后右摇杆按下 0.1 秒、等 0.5 秒，重复 10 次，跑完停止（约 8 秒）。
这 8 秒里发按键报文会回 `FE`，程序连上时先停脚本，不受影响。

烧进去的 44 个字节：

```
2C 00 08 C8 96 0A 08 32 96 0A 08 32 96 0A 08 32 96 0A 08 32 96 0A 08 32
96 0A 08 32 96 0A 08 32 96 0A 08 32 96 0A 08 32 96 0A 08 32
```

- 前 2 个字节是脚本结束地址，小端，`0x002C` = 44；第 2 个字节最高位是 0，表示上电自动运行。指令从地址 2 开始。
- `08 C8`：等待，`0 0001 0` 后面 10 位是时长，单位 10 ms，`0xC8` = 200 → 2000 ms。
- `96 0A`：按键，`10` + 5 位键号 + `0`，键号 11 是右摇杆按下（按钮位 `0x800`），第 2 字节是按住时长，单位 10 ms，`0x0A` → 100 ms。
- `08 32`：等待 500 ms。

编码按固件 `EasyCon.c` 的 `EasyCon_script_task` 解出来，和上位机 `src/EasyCon.Script/Assembly/Instructions` 里的写法一致。

## 烧录和清空

- 烧录：发 `A5 地址低7位 地址高7位 长度低7位 长度高7位 82`，回 `81`；再发数据，回 `82`。
  每包最多 20 字节（上位机 `NintendoSwitch.Flash` 用的包大小）。
- 清空：在地址 0 烧 `FF FF`（上位机 `HexWriter.EmptyAsm`），结束地址变成 0，上电不跑任何东西。
- 另外一次测试里，握手轮询（反复发 `A5 A5 81`）之后接着停脚本、发按键报文，单片机回了 `00`。
  重新清空输入缓冲、握手、停脚本以后正常，原因没查。

## 连不上的时候（2026-11-29 下午）

现象：串口握手正常（`A5 A5 81` 回 `80`，版本回 `46`），但 HOME 菜单左下角没有手柄图标，Switch 没认到单片机。
这次是手动进「手柄」设置页面后连上的（页面里 USB 手柄占 1 号位），没查出是哪个原因造成的。

处理：

- 只拔 TTL 不够：单片机是从 Switch 的 USB 取电的，拔掉 TTL 它照样有电，不会重启。
- 要彻底断电重来：Switch 那头的 USB 和电脑那头的 TTL 都拔掉，接回时先插 Switch 那头，再插电脑那头
  （伊机控 wiki「Arduino Uno R3 ATmega16U2单片机使用教程」的顺序）。
- 或者进「手柄 → 更改握法/顺序」，断开所有外接手柄，再让单片机连上，这时一定是 1 号位。

查到的可能原因，都没有验证：

1. TTL 漏电：TTL 的 TX/RX 一直带电，会从 RX 引脚漏进芯片，Switch 断电时 16U2 断不干净，可能卡住不重新连接，
   这时串口握手照样正常（[PokemonAutomation：Power Glitching](https://pokemonautomation.github.io/PowerGlitching.html)）。
   换杜邦线没用，线还是带电。
2. 底座断电：Switch 插进、拔出底座时底座会瞬间断掉所有 USB 口的电，断得不彻底时板子不重启、直接卡住。
   PokemonAutomation 把 UNO R3 列在受影响的板子里（同上）。
3. 开机脚本的按键被丢：固件在 Switch 配置好它之前收到的按键直接丢掉（上面「回 FF 不代表 Switch 收到了」），
   脚本照样往下跑，Switch 识别得慢时「等 2 秒再按 10 次右摇杆按下」可能全被丢掉。

## 让单片机从电脑取电（没有做）

PokemonAutomation 的做法：TTL 的 5V 串一个肖特基二极管（1N5817）接到板子的供电脚，
Switch 断电时板子还有电脑供电，不会跟着掉电。接法：TTL 红线（5V）→ 1N5817 正极 → 负极（有环那头）→ 单片机「5V」排针。

没做的原因：

- PokemonAutomation 说 Uno 没分析、没测试过，这个接法是给 Pro Micro、Pico 这些板子的。
- UNO R3 的 USB 5V 经过一个 P 沟道 MOSFET（FDN340P）才到 5V，有人分析从 5V 排针灌进去的电会顺着它的体二极管
  倒流回 USB，往 Switch 的 USB 口送电；也有人说 5V 排针本来就是给外部供电用的，没找到官方说法
  （[Arduino 论坛：Uno R3, 5v in and USB](https://forum.arduino.cc/t/uno-r3-5v-in-and-usb/1430419)、
  [FDN340P drawn incorrectly on schematic](https://forum.arduino.cc/t/fdn340p-drawn-incorrectly-on-schematic/145037)）。
  要接的话先量：Switch 那头拔掉，量单片机 USB 线的 5V 和 GND 之间有没有 4 伏多。

## 换硬件

PokemonAutomation 说下面几种不受断电问题影响（[Controller List](https://pokemonautomation.github.io/ControllerList.html)）：

- ESP32-S3：有线，「目前最好的有线方案」。板上两个 USB 口，「COM/UART」接电脑（自带串口，不用 TTL），
  「USB/OTG」接 Switch；要买两个 USB 口的版本（[ESP32-S3 说明](https://pokemonautomation.github.io/SetupGuide/Controllers/Controller-ESP32-S3.html)）。
- Pico W / Pico 2 W：无线（蓝牙模拟无线 Pro 手柄），电从电脑来，刷固件拖一个 .uf2 进去；
  无线会偶尔断，要放在离 Switch 1 米以内（[Pico W 说明](https://pokemonautomation.github.io/SetupGuide/Controllers/Controller-PicoW-USB.html)）。
- 16U2 上能换的只有 PokemonAutomation 停止支持的 PABotBase1，模拟的也是有线手柄，连接规则跟伊机控一样，换了解决不了。

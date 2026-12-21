# SPINE-75 (Split75-ChocV2) ZMK 固件使用与刷机指南

本仓库根目录已内置完整的 ZMK 配置（`.github/workflows/build.yml`、`build.yaml`、`config/`），推送至 GitHub 即可自动触发 GitHub Actions 云编译，无需在本地配置 Zephyr 编译环境。

---

## 1. 固件功能总览
- **ZMK Studio 实时改键**：支持网页端 [zmk.studio](https://zmk.studio) 与桌面端通过 USB-C 或蓝牙直连实时改键、调层（预留 2 个空白层可直接新建）。**连接时按 `Fn + Esc` 解锁 ZMK Studio**。
- **1.3" SH1106/CH1116 横屏键灵屏（左额头）**：集成原生横屏 `128×64` 模块 `englmaxi/zmk-dongle-display`（锁定 `v0.3` 绿标 commit `c6c4be11`），同屏显示 **横屏 Bongo Cat 打字动画 + USB/BT1~5 状态 + 实时 WPM + 左右双边独立电量 + 修饰键与 Caps/Num 锁状态 + 当前层名**；2.5 分钟无操作自动熄屏防烧屏。
- **双额头物理旋控（已按真实编码器定位数 1:1 精校）**：
  - **左额头 TTC 11mm 鼠标滚轮（24 定位）**：默认层 = **真实鼠标滚轮上下滚动**（按下 = 鼠标中键）；`Fn` 层 = **RGB 亮度增减**（按下 = 开关 RGB）。
  - **右额头 EC11 旋钮（20 定位 20 正脉冲）**：默认层 = **音量加减**（按下 = 静音）；`Fn` 层 = **顺序轮切 5 通道蓝牙 (`BT_NXT/PRV`)**（按下 = 切换 USB/蓝牙输出）。
- **单手效率快捷键**：左手拇指按住 `LFn`（或长按左空格）+ `W/A/S/D` 可直接单手方向键；`Fn + 1~5` 直切 5 通道蓝牙；`Fn + Backspace` 清除当前蓝牙配对；`Fn + Del` 让左主控软进 UF2 刷机模式（右半边请用卡针双击背面 `RST` 针孔）。
- **极致续航与零漏电**：蓝牙无操作 **2.5 分钟（150 秒）自动灭灯 + 熄屏**并拉低 `P0.08` 彻底物理切断 `AO3401A` MOS 管供电（静态漏电 `< 1 μA`）；15 分钟进入微安级深度休眠，任意按键秒唤醒；配双边 `305080`（约 `2000mAh`）电池。
- **无冲模式与去抖**：默认 **模式 B（6KRO + 全修饰键，兼容主板 BIOS/UEFI）**，已配置 `5ms` 利落按下/释放去抖；若需开启 86 键全无冲（模式 A），取消 `config/boards/shields/split75/split75_left.conf` 中 `# CONFIG_ZMK_HID_REPORT_TYPE_NKRO=y` 的注释重新编译即可。

---

## 2. GitHub Actions 一键云编译步骤
1. 将本仓库推送至 GitHub（如 `SPINE-75`），或直接 Fork 本仓库：
   ```bash
   git add .
   git commit -m "feat: SPINE-75 ZMK firmware"
   git remote set-url origin https://github.com/<你的用户名>/SPINE-75.git
   git push -u origin main
   ```
2. 打开仓库的 **Actions** 页面，等待约 2~3 分钟绿勾通过，下载产物 `firmware.zip`，解压后得到 3 个 `.uf2` 文件：
   - `spine75_left_central.uf2`（刷入**左半边** SuperMini nRF52840）
   - `spine75_right_peripheral.uf2`（刷入**右半边** SuperMini nRF52840）
   - `spine75_settings_reset.uf2`（首次配对或换主控异常时用于清空配对记录）

---

## 3. 首次刷机与左右分体配对步骤
1. 用 USB-C 连左半边 → 用卡针**双击背面复位孔** → 电脑弹出 `NICENANO` U 盘 → 拖入 `spine75_left_central.uf2`（自动重启即完成）。
2. 用 USB-C 连右半边 → **双击背面复位孔** → 拖入 `spine75_right_peripheral.uf2`。
3. 拔线、同时打开左右两半的物理电源开关，约 2~3 秒后左右半边自动完成无线配对；电脑/手机搜索蓝牙设备 **`SPINE-75`** 连接即可。
4. *(若日后左右连不上：先给左右两边都刷一遍 `spine75_settings_reset.uf2`，再重新分别刷入左/右正式固件即可秒恢复。)*

---

## 4. 可选排错提示
- **如果某天三方模块 `zmk-dongle-display` 上游更新导致编译冲突**：只需在 `build.yaml` 中将 `shield: split75_left dongle_display` 改为 `shield: split75_left`，并将 `config/boards/shields/split75/split75_left.conf` 中 `CONFIG_ZMK_DONGLE_DISPLAY_*` 与 `CONFIG_ZMK_DISPLAY_STATUS_SCREEN_CUSTOM=y` 注释掉，即可立即切回 ZMK 原生内置横屏状态屏。
- **如果滚轮或 EC11 旋转方向与直觉相反**：调换对应 overlay 中 `a-gpios` 与 `b-gpios` 的引脚，或在 `config/split75.keymap` 中把 `bindings` 的前后两个动作互换即可。

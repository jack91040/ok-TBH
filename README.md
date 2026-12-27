# tbh-auto

[English](README_en.md) | 中文

Taskbar Hero（TBH）自动化工具，基于 [ok-script](https://github.com/ok-oldking/ok-script) 的壳子重写，自带 GUI、配置界面、测试、EXE 打包与更新流程。

## 功能

任务拆成三个独立的 TriggerTask，可在界面分别开关、各自配置：

- **自动开宝箱**：后台截图检测棕色宝箱，切前台按 `Space` 开箱；棕色宝箱为 `INVEN FULL` 时不动。
- **自动存仓**：检测到 `INVEN FULL` 时按 `Tab` 开菜单 → 仓库存东西；按「是否有材料仓库」配置分两种顺序：
  - **有材料仓库**（游戏 **DLC 购买**的内容，不是本体自带）：先存材料仓库 —— 点一次「仓库 < 背包」自动归入各材料分类页 → 仍满则交给合成任务；
  - **只有普通仓库**（未购 DLC，最多 2 页）：先由合成任务合成 → 仍满再存普通仓库 —— 逐页点数字页签（1、2…）→「仓库 < 背包」，已满（49/49）的页跳过。
- **自动合成**：在魔方里循环「点箭头清空格子 → 自动填充 → 合成」；点合成后每秒轮询结果，最多等 15 秒，超时关掉魔方重开再试；直到自动填充凑不满 9 件停止。

坐标按 1940x1784 参考窗口标定，运行时按实际帧尺寸比例换算；阈值与检测逻辑在 `src/tasks/tbh_detect.py`（纯函数，可离线测）。

**检测驱动**：自动开宝箱开着时由它抓帧检测，并把宝箱区状态写给另外两个任务；自动存仓 / 自动合成每秒只读这份状态，不再自己抓帧（启动时还没检测到就等它出结果）。把自动开宝箱关掉后，这两个任务才回退到自己抓帧检测，保持各自可独立工作。

## 开发运行

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ --no-deps -r requirements.txt
.\.venv\Scripts\python.exe main_debug.py
```

离线检测测试：

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_tbh_detect
```

## 启动 / 打包 / 更新

- `main.py` 是启动入口，GUI 用 Qt；`pyappify.yml` 定义安装包与 Global/China 两个分发配置。
- `.github/workflows/build.yml` 监听 `v*` tag：跑测试 → 内联 ok-script → 用 PyAppify 打 EXE → 校验安装包 → 发 Release。
- 每个 profile 产出发装版（setup）、HTTP 安装版（http-update）和免安装便携包（full zip）三类文件。
- Global 与 China 都从源码仓库 `jack91040/ok-TBH` 更新，更新源为 GitHub；未接入 CNB 与 Mirror酱。

## 仓库与文档

- 源码仓库：<https://github.com/jack91040/ok-TBH>（`pyappify.yml`、`build.yml`、`src/config.py` 的链接都已指向这里）。
- 发版：推 `v*` tag 即可，Actions 会跑测试、打包并创建 Release。
- 文档站：<https://jack91040.github.io/ok-TBH/>（需在仓库 Settings → Pages 将 Source 设为 GitHub Actions）。
- 开发入口：`AGENTS.md` 与 `.agents/skills/ok-script-develop/SKILL.md`。

## 致谢

- [ok-script](https://github.com/ok-oldking/ok-script)

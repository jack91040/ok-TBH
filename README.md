# tbh-auto

[English](README_en.md) | 中文

Taskbar Hero（TBH）自动化工具，基于 [ok-script](https://github.com/ok-oldking/ok-script) 的壳子重写，自带 GUI、配置界面、测试、EXE 打包与更新流程。

## 功能

任务拆成三个独立的 TriggerTask，可在界面分别开关、各自配置：

- **自动开宝箱**：后台截图检测棕色宝箱，切前台按 `Space` 开箱；棕色宝箱为 `INVEN FULL` 时不动。
- **自动存仓**：检测到 `INVEN FULL` 时按 `Tab` 开菜单 → 仓库 → 点一次「仓库 < 背包」（自动归入各分类页）→ 关菜单；存完仍满则通知合成任务。
- **自动合成**：在魔方里循环「点箭头清空格子 → 自动填充 → 合成」；点合成后每秒轮询结果，最多等 15 秒，超时关掉魔方重开再试；直到自动填充凑不满 9 件停止。

坐标按 1940x1784 参考窗口标定，运行时按实际帧尺寸比例换算；阈值与检测逻辑在 `src/tasks/tbh_detect.py`（纯函数，可离线测）。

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
- `.github/workflows/build.yml` 监听 `v*` tag：跑测试 → 打 EXE → 发 Release → 触发 Mirror酱上传。
- Global 暂时直接从源码仓库更新；China 走 Mirror酱 / CNB（模板已带，等仓库与密钥补齐）。
- Mirror酱 workflow 已保留。

## 待补（GitHub 仓库确定后）

全局搜索 `YOUR_GITHUB_USER`、`YOUR_CNB_USER` 并替换；另需配置 Secrets：`CNB_TOKEN`、`OK_GH`、`MirrorChyanUploadToken`，以及 Mirror酱 rid（当前占位 `tbh-auto`）。`build.yml` 里的 Sync Repositories 步骤暂时注释，等独立更新仓库建好后再启用，并把 Global 的 `git_url` 改回 `tbh-auto-update.git`。

## 致谢

- [ok-script](https://github.com/ok-oldking/ok-script)

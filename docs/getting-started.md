# 快速开始

## 1. 获取仓库

clone 本项目：

```bash
git clone https://github.com/jack91040/ok-TBH.git
cd ok-TBH
```

## 2. 安装 Python 3.12 和项目依赖

安装 [Python 3.12.10](https://www.python.org/downloads/release/python-31210/)，然后在仓库目录中执行：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
$PypiIndex = "https://pypi.org/simple/"
python -m pip install --index-url $PypiIndex --upgrade pip
```

安装 Qt 桌面界面的依赖（ok-script `3.0.27b7`）：

```powershell
python -m pip install --index-url $PypiIndex --no-deps --upgrade -r requirements.txt
```

锁定文件用于可重复安装，是日常开发的推荐方式。如果需要直接从
`pyproject.toml` 解析最新的兼容依赖，可以使用：

```powershell
python -m pip install --index-url $PypiIndex ".[qt]"
```

官方 PyPI 的 pip 索引入口是 `https://pypi.org/simple/`，而不是网站首页
`https://pypi.org/`；使用后者会导致 `No matching distribution found`，即使该包实际存在。

通常不需要管理员权限。如果目标游戏以管理员权限运行，自动化程序也需要以相同权限启动，否则截图或输入可能无法生效。

## 3. 运行

目标游戏（`TaskBarHero.exe`）启动后，运行 Debug 模式：

```powershell
.\.venv\Scripts\python.exe main_debug.py
```

在界面里开启需要的任务（自动开宝箱 / 自动存仓 / 自动合成），按运行热键启动。

## 4. 运行测试

离线检测测试（不依赖游戏窗口）：

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_tbh_detect
```

也可以执行 `run_tests.ps1` 跑完 `tests/` 下的全部测试文件。

## 下一步

1. 按[应用配置](configuration.md)查看应用名称、运行目标、图标和更新仓库。
2. 按[任务开发](tasks.md)了解三个任务的结构与扩展方式。
3. 验证完成后，按[打包与发布](release.md)推送 tag 触发构建。

# 打包与发布

## 发布相关文件

- `.github/workflows/build.yml`：监听 `v*` tag，运行测试、内联 ok-script、用 PyAppify 打包、校验安装包并创建 GitHub Release。
- `.github/workflows/docs.yml`：构建并部署 MkDocs 文档站点到 GitHub Pages。
- `pyappify.yml`：定义应用名称、入口、图标、Python 版本和更新仓库（China / Global 两个 profile）。
- `pyproject.toml`：定义 Qt 和文档依赖 profile；`web` 为桌面应用的兼容别名。
- `requirements.txt`：编译的安装锁定文件；`requirements-web.txt` 引用同一锁定文件以兼容旧命令。
- `deploy.txt`：独立更新仓库预留的同步文件列表（当前未启用同步）。
- `test_http_setup.py`：构建后校验安装版 / HTTP 安装版 / 便携包并试跑 HTTP 包装器。

## 构建流程

推送符合 `v*` 的 tag 后，`build.yml` 依次执行：

1. 配置 Git 身份，检出代码（含 LFS）。
2. 安装 Python 3.12 和锁定依赖（`pip install --no-deps -r requirements.txt`）。
3. `python -m ok.update.inline_ok_requirements --tag <tag>` 把 ok-script 内联进源码，提高更新速度。
4. 逐个运行 `tests/*.py`。
5. `ok-oldking/pyappify-action` 打包，`package_update: true` 生成安装包与 HTTP 更新清单。
6. `python test_http_setup.py pyappify_dist` 校验安装包并启动 HTTP 包装器。
7. `softprops/action-gh-release` 创建 Release 并上传 `pyappify_dist/*`。

## Release 产物

每个 profile（Global / China）生成三类文件：

- `tbh-auto-win32-<Profile>-setup-<版本>.exe`：完整安装包（自带 Python 依赖）。
- `tbh-auto-win32-<Profile>-setup-<版本>-http-update.exe`：HTTP 安装包，无需 Git 和 pip，使用 GitHub ZIP 更新。
- `tbh-auto-win32-<Profile>-full-<tag>.zip`：便携包，解压后运行 `tbh-auto.exe` 或 `tbh-auto.cmd`，用 `tbh-auto-updater.cmd` 增量更新。

Global 与 China 的 `git_url` 都指源码仓库，更新源为 GitHub；未接入 CNB 与 Mirror酱。

## 推送版本 tag

提交并推送改动后，创建符合 `v*` 规则的 tag：

```bash
git add .
git commit -m "Release v0.1.0"
git push origin HEAD
git tag v0.1.0
git push origin v0.1.0
```

GitHub Actions 会运行测试、打包并创建对应的 GitHub Release。发布前确认仓库 **Settings → Actions → General** 的 Workflow permissions 允许工作流写入（`build.yml` 已声明 `permissions: contents: write`）。

## 文档站点

推送 `main` 或手动运行 `Docs` workflow 会构建文档并部署到 GitHub Pages；需先在 **Settings → Pages** 将 Source 设为 **GitHub Actions**。

## 依赖锁定

修改依赖后，使用项目虚拟环境重新编译锁定文件：

```powershell
python -m piptools compile --extra qt --strip-extras --no-header --output-file requirements.txt pyproject.toml
python -m piptools compile --extra docs --strip-extras --no-header --output-file requirements-docs.txt pyproject.toml
```

Qt 锁定文件使用 `--no-deps` 安装。ok-script 3 使用 `ok-pyside-minimal`，
无需手动删除 PySide6 依赖。`requirements-web.txt` 保持引用 `requirements.txt`。

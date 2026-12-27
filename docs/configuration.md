# 应用与运行目标配置

## 应用设置

`src/config.py` 中的主要配置：

- `gui_title`：应用窗口名称（`TBH Auto`）。
- `gui_icon`：GUI 图标路径。
- `config_folder` / `screenshots_folder`：任务配置与截图目录。
- `links`：项目主页、反馈渠道等链接。
- `trigger_tasks`：后台任务注册列表（自动开宝箱 / 自动存仓 / 自动合成）。
- `onetime_tasks`：本项目为空，未注册依赖 OCR 的 `DiagnosisTask`。
- `template_matching`：模板匹配设置，`template_folder` 指向 `assets/templates`（由 `ok_templates/` 的 COCO 标注导出）。

## 运行目标

本项目只配置 Windows 原生窗口：

```python
'windows': {
    'exe': ['TaskBarHero.exe'],
    'hwnd_class': 'UnityWndClass',
    'interaction': ['Pynput'],
    'capture_method': ['WGC', 'BitBlt_RenderFull', 'BitBlt'],
    'require_bg': True,
    'check_hdr': False,
    'force_no_hdr': False,
},
```

说明：

- TBH 是透明背景的 Unity 窗口，后台消息点击无效；真实鼠标和键盘（`Pynput`）需要先把窗口切到前台，`BaseTBHTask` 里有切前台逻辑。
- 窗口不是 16:9（2x 缩放实测 1940x1784），所以没有设置 `supported_resolution`；检测坐标按参考分辨率 1940x1784 标定，运行时按实际帧尺寸比例换算。
- 游戏自带「设置 → 图形 → 窗口缩放」五档（1x / 1.25x / 1.5x / 2x / 3x），对应窗口尺寸 970x892 / 1212x1115 / 1455x1338 / 1940x1784 / 2910x2676，五档均按比例换算检测与点击坐标。部分「缩放 × 系统 DPI」组合下游戏会把整个画面在窗口内水平平移，`tbh_detect.layout_offset` 用底部战斗条带左边缘实测偏移，检测区域与点击坐标同时补偿（帧外点击自动跳过）。
- `start_timeout` 为启动等待超时；`custom_tasks` 保持开启，可在 GUI 中创建自定义任务脚本。

## 运行补丁

`src/patches.py` 在 `main.py` / `main_debug.py` 启动时由 `apply_all()` 应用：

- 鼠标输入类强制 `keep_on_top=True`，避免切前台后被遮挡。
- 替换 BitBlt 截图实现：`PrintWindow` 先画到兼容的内存 DC，再拷贝出帧，避免透明窗口在每次抓帧时瞬间黑底造成的画面频闪。

## 替换图标

用自己的资源替换 `icons/icon.png` 和 `icons/icon.ico`。保持文件名不变可以避免额外配置；如需改名，同步修改 `src/config.py` 和 `pyappify.yml` 中的路径。

## 更新仓库

修改 `pyappify.yml` 中应用名称、profile 名称和 `git_url`：

- 当前 Global / China 两个 profile 的 `git_url` 都指向源码仓库 `https://github.com/jack91040/ok-TBH.git`，更新源为 GitHub。
- 正式发布建议使用独立的轻量更新仓库；切换时同步修改 `pyappify.yml` 的 `git_url` 与 `.github/workflows/build.yml` 中的同步目标和 Secrets。

# 任务开发

## 任务结构

三个任务都是独立的后台触发任务（`TriggerTask`），可分别开关和配置：

- `src/tasks/AutoChestTask.py`：自动开宝箱。抓帧检测宝箱区，棕色宝箱切前台按 `Space`；开启时把宝箱区状态共享给另外两个任务。
- `src/tasks/AutoStashTask.py`：自动存仓。看到 `INVEN FULL` 后按 `has_material_depot` 配置存材料仓库或普通仓库，并在需要时把后续动作交给合成任务。
- `src/tasks/AutoSynthTask.py`：自动合成。在魔方里清空 → 自动填充 → 合成，轮询结果，超时重开。

共用能力集中在 `src/tasks/BaseTBHTask.py`：截图取帧、前台切换、仓库面板开关、材料仓库/普通仓库存仓流程、合成流程，以及任务间的状态标记（`_synth_pending`、`_stash_pending`、`_chest_state`）。

画面检测是纯函数，放在 `src/tasks/tbh_detect.py`（输入 RGB ndarray，坐标按 1940x1784 参考分辨率标定并按帧尺寸比例换算），不依赖 ok 框架，方便离线测试。

## 创建与注册任务

任务类通常在 `__init__()` 中设置名称、描述、默认配置和配置描述，在 `run()` 中实现自动化逻辑。当前注册在 `src/config.py`：

```python
'trigger_tasks': [
    ["src.tasks.AutoChestTask", "AutoChestTask"],
    ["src.tasks.AutoStashTask", "AutoStashTask"],
    ["src.tasks.AutoSynthTask", "AutoSynthTask"],
],
```

一次性任务使用 `onetime_tasks` 列表；本项目未注册 ok-script 自带的 `DiagnosisTask`（它依赖 OCR 配置，本项目不用 OCR）。

新增任务时沿用 `BaseTBHTask` 的前台点击与取帧方式：TBH 是透明背景的 Unity 窗口，真实输入（Pynput）需要先切前台，后台消息点击无效；截图链路有补丁，见[应用配置](configuration.md)。

## 常用能力

- `default_config` 增加任务配置默认值，`config_type` 选择控件类型，`config_description` 写配置说明。
- `self.info_set()` 在界面展示任务状态，`self.log_info(..., notify=True)` 发送通知。
- `self.config.get(...)` 读取用户配置。
- 任务间通过 `publish_chest_state()` / `get_chest_state()` 共享检测结果，避免存仓、合成重复抓帧造成画面频闪。

## AI 辅助开发

仓库内置以下 Agent Skills（位于 `.agents/skills/`）：

- `ok-script-develop`：开发入口，指向当前安装版本 ok-script 包内的 `develop` 等技能。
- `ok-script-tasks`：创建、修改和注册任务类。
- `ok-script-codegen`：根据需求或截图生成任务自动化逻辑。
- `ok-script-i18n`：同步任务名称、描述和配置项翻译。

## 验证

```powershell
python main_debug.py
python -m unittest tests.test_tbh_detect
```

新增测试放在 `tests/` 下，发布工作流会执行该目录中的全部测试文件。

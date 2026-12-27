# -*- coding: utf-8 -*-
"""自动合成：FULL 时在魔方里连续「清空 -> 自动填充 -> 合成」，直到凑不满 9 件。

两种顺序（跟 AutoStashTask 配合，由 `has_material_depot` 配置决定）：
- 有材料仓库（DLC）：等 AutoStashTask 先存材料仓库并标记 `_synth_pending` 后再合成；
- 只有普通仓库（未购 DLC）：本任务先合成，合成后仍 FULL 则标记 `_stash_pending`，
  交给 AutoStashTask 逐页存普通仓库。
"""
import time

from ok import TriggerTask

from src.tasks import tbh_detect as td
from src.tasks.BaseTBHTask import BaseTBHTask


class AutoSynthTask(BaseTBHTask, TriggerTask):
    """FULL 时在魔方里合成装备。

    有材料仓库：存仓任务先存材料并标记后运行（也支持单独启用）。
    只有普通仓库：先合成，仍满再标记存普通仓库。
    单次合成点完后每秒轮询结果，最多等 merge_wait_seconds（默认 15s）；超时关掉魔方重开再试。
    """

    _last_synth_ts = 0.0

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "自动合成"
        self.description = (
            "背包仍满时在魔方中自动清空、填充并合成装备，连续执行直到凑不满 9 件；"
            "合成 loading 每秒轮询，超时自动重开魔方。"
            "有材料仓库（DLC）时在存材料之后跑；只有普通仓库时先跑，仍满再交给存仓任务。"
        )
        self.default_config.update({
            "scan_interval": 1.0,
            "cooldown": 20.0,
            "merge_poll_interval": 1.0,
            "merge_wait_seconds": 15.0,
            "max_rounds": 12,
            "reopen_retries": 2,
        })
        self.config_description.update({
            "scan_interval": "检测间隔（秒），默认 1.0。",
            "cooldown": "两次合成尝试的最短间隔（秒），默认 20。",
            "merge_poll_interval": "点合成后轮询结果的间隔（秒），默认 1.0。",
            "merge_wait_seconds": "单次合成最多等待秒数，默认 15；超时关闭魔方重新打开再试。",
            "max_rounds": "单轮最多合成次数，默认 12（安全阀）。",
            "reopen_retries": "单次合成超时后最多重开魔方次数，默认 2。",
        })
        self.trigger_interval = 1.0

    def should_trigger(self):
        self.trigger_interval = self._cfg_number("scan_interval", 1.0, 0.2, 10.0)
        return super().should_trigger()

    def _stash_task_enabled(self):
        try:
            from src.tasks.AutoStashTask import AutoStashTask
            task = self.get_task_by_class(AutoStashTask)
            return bool(task is not None and task.enabled)
        except Exception:
            return False

    def run(self):
        state = self.get_chest_state()
        if state is None:
            # 开宝箱任务开着但还没出第一笔检测结果
            self.set_status("合成状态", "等待自动开宝箱检测")
            return False
        if state != td.STATE_FULL:
            BaseTBHTask._synth_pending = False
            BaseTBHTask._stash_pending = False
            self.set_status("合成状态", "非满仓")
            return False

        has_material = self.has_material_depot()
        stash_enabled = self._stash_task_enabled()
        if has_material:
            # 有材料仓库：先存材料仓库 -> 存仓任务标记 _synth_pending -> 才轮到合成
            if not BaseTBHTask._synth_pending:
                if stash_enabled:
                    self.set_status("合成状态", "FULL 等待存仓任务先处理")
                    return False
                cooldown = self._cfg_number("cooldown", 20.0, 1.0, 600.0)
                if time.time() - self._last_synth_ts < cooldown:
                    return False
        else:
            # 只有普通仓库：先合成；合成后仍满由存仓任务存普通仓库（存仓任务禁用时不等）
            if stash_enabled and BaseTBHTask._stash_pending:
                self.set_status("合成状态", "FULL 等待存仓任务存普通仓库")
                return False
            cooldown = self._cfg_number("cooldown", 20.0, 1.0, 600.0)
            if time.time() - self._last_synth_ts < cooldown:
                return False

        BaseTBHTask._synth_pending = False
        self._last_synth_ts = time.time()
        self.set_status("合成状态", "FULL -> 合成中")
        n = self.do_synth_flow()
        self.sleep(0.5)
        rgb2 = self.grab_rgb()
        state2, _ = self.detect_state(rgb2)
        self.publish_chest_state(state2)
        if state2 != td.STATE_FULL:
            BaseTBHTask._stash_pending = False
            self.log_info(f"合成 {n} 次后 FULL 已解除")
            self.set_status("合成状态", f"合成 {n} 次，FULL 已解除")
            return True
        if has_material:
            self.log_warning(f"合成 {n} 次后 FULL 仍在（装备凑不满 9 件或背包仍满）")
            self.set_status("合成状态", f"合成 {n} 次，FULL 仍在")
        else:
            if stash_enabled:
                BaseTBHTask._stash_pending = True
                self.log_warning(f"合成 {n} 次后 FULL 仍在 -> 标记需要存普通仓库")
                self.set_status("合成状态", f"合成 {n} 次，FULL 仍在，等待存普通仓库")
            else:
                self.log_warning(f"合成 {n} 次后 FULL 仍在（未启用存仓任务）")
                self.set_status("合成状态", f"合成 {n} 次，FULL 仍在")
        return True

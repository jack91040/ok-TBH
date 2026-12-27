# -*- coding: utf-8 -*-
"""自动合成：存仓后仍 FULL 时在魔方里连续「清空 -> 自动填充 -> 合成」，直到凑不满 9 件。"""
import time

from ok import TriggerTask

from src.tasks import tbh_detect as td
from src.tasks.BaseTBHTask import BaseTBHTask


class AutoSynthTask(BaseTBHTask, TriggerTask):
    """FULL 且被存仓任务标记后运行；也支持单独启用（没有存仓任务时）。

    单次合成点完后每秒轮询结果，最多等 merge_wait_seconds（默认 15s）；超时关掉魔方重开再试。
    """

    _last_synth_ts = 0.0

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "自动合成"
        self.description = "背包仍满时在魔方中自动清空、填充并合成装备，连续执行直到凑不满 9 件；合成 loading 每秒轮询，超时自动重开魔方。"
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
            "cooldown": "单独启用（不经过存仓任务）时，两次合成尝试的最短间隔（秒），默认 20。",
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
        rgb = self.grab_rgb()
        state, _info = self.detect_state(rgb)
        if state != td.STATE_FULL:
            BaseTBHTask._synth_pending = False
            self.info_set("合成状态", "非满仓")
            return False

        pending = bool(BaseTBHTask._synth_pending)
        if not pending:
            # 存仓任务启用时，先让它存仓解除或标记；没启用存仓任务才直接合成
            if self._stash_task_enabled():
                self.info_set("合成状态", "FULL 等待存仓任务先处理")
                return False
            cooldown = self._cfg_number("cooldown", 20.0, 1.0, 600.0)
            if time.time() - self._last_synth_ts < cooldown:
                return False

        BaseTBHTask._synth_pending = False
        self._last_synth_ts = time.time()
        self.info_set("合成状态", "FULL -> 合成中")
        n = self.do_synth_flow()
        self.sleep(0.5)
        rgb2 = self.grab_rgb()
        state2, _ = self.detect_state(rgb2)
        if state2 != td.STATE_FULL:
            self.log_info(f"合成 {n} 次后 FULL 已解除")
            self.info_set("合成状态", f"合成 {n} 次，FULL 已解除")
            return True
        self.log_warning(f"合成 {n} 次后 FULL 仍在（装备凑不满 9 件或背包仍满）")
        self.info_set("合成状态", f"合成 {n} 次，FULL 仍在")
        return True

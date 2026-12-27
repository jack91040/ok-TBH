# -*- coding: utf-8 -*-
"""自动存仓：棕色箱子 INVEN FULL 时打开仓库，点一次「仓库<背包」存材料。"""
import time

from ok import TriggerTask

from src.tasks import tbh_detect as td
from src.tasks.BaseTBHTask import BaseTBHTask


class AutoStashTask(BaseTBHTask, TriggerTask):
    """FULL -> 存仓（材料一次入库）；存完仍 FULL 则标记需要合成，由 AutoSynthTask 接力。"""

    _last_stash_ts = 0.0

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "自动存仓"
        self.description = "棕色宝箱 INVEN FULL 时打开仓库点一次「仓库<背包」存入材料；存完仍满则通知自动合成任务继续。"
        self.default_config.update({
            "scan_interval": 1.0,
            "cooldown": 20.0,
        })
        self.config_description.update({
            "scan_interval": "检测间隔（秒），默认 1.0。",
            "cooldown": "两次存仓之间的最短间隔（秒），默认 20；防止反复抢前台开菜单。",
        })
        self.trigger_interval = 1.0
        self._last_logged_full = False

    def should_trigger(self):
        self.trigger_interval = self._cfg_number("scan_interval", 1.0, 0.2, 10.0)
        return super().should_trigger()

    def run(self):
        rgb = self.grab_rgb()
        state, _info = self.detect_state(rgb)
        if state != td.STATE_FULL:
            self._last_logged_full = False
            self.info_set("存仓状态", "非满仓")
            return False
        if not self._last_logged_full:
            self._last_logged_full = True

        now = time.time()
        cooldown = self._cfg_number("cooldown", 20.0, 1.0, 600.0)
        if now - self._last_stash_ts < cooldown:
            return False
        self._last_stash_ts = now

        self.info_set("存仓状态", "FULL -> 存仓中")
        self.log_info("棕色箱子 FULL -> 开始存仓")
        ok = self.do_stash_flow()
        self.sleep(0.4)
        rgb2 = self.grab_rgb()
        state2, _ = self.detect_state(rgb2)
        if state2 != td.STATE_FULL:
            self.log_info(f"存仓流程返回 {ok}，FULL 已解除")
            self.info_set("存仓状态", "FULL 已解除")
            return True
        BaseTBHTask._synth_pending = True
        self.log_info(f"存仓流程返回 {ok}，FULL 仍在 -> 标记需要合成")
        self.info_set("存仓状态", "FULL 仍在，等待自动合成")
        return True

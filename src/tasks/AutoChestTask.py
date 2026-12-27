# -*- coding: utf-8 -*-
"""自动开宝箱：只认棕色普通宝箱，切前台发 Space 开所有宝箱。"""
from ok import TriggerTask

from src.tasks import tbh_detect as td
from src.tasks.BaseTBHTask import BaseTBHTask


class AutoChestTask(BaseTBHTask, TriggerTask):
    """棕色箱子在 -> 切前台按 Space；棕色箱子 INVEN FULL 时不动，交给存仓/合成任务。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "自动开宝箱"
        self.description = "检测棕色宝箱并切前台按 Space 开启；棕色宝箱变成 INVEN FULL 时交给存仓/合成任务处理。"
        self.default_config.update({
            "scan_interval": 0.5,
        })
        self.config_description.update({
            "scan_interval": "检测间隔（秒），默认 0.5；检测到棕色箱子后会按 Space 开启。",
        })
        self.trigger_interval = 0.5
        self._last_logged_state = None

    def should_trigger(self):
        self.trigger_interval = self._cfg_number("scan_interval", 0.5, 0.2, 10.0)
        return super().should_trigger()

    def run(self):
        rgb = self.grab_rgb()
        state, info = self.detect_state(rgb)
        if state != self._last_logged_state:
            self._last_logged_state = state
            if state == td.STATE_CHEST:
                self.log_info(f"检测到棕色箱子 {info}")
            elif state == td.STATE_FULL:
                self.log_info("棕色箱子为 INVEN FULL（满仓），等待存仓/合成任务")
            elif state == td.STATE_IGNORE and info:
                self.log_info(f"忽略非目标宝箱/特效：{info.get('kind')}")
            else:
                self.log_info("宝箱区为空")

        if state == td.STATE_FULL:
            self.info_set("宝箱状态", "棕色箱子 INVEN FULL（满仓）")
            return False
        if state == td.STATE_CHEST:
            self.info_set("宝箱状态", "棕色箱子 -> Space")
            with self.foreground_session() as fg:
                if not fg:
                    self.log_warning("开箱：拉不到 TBH 前台，本轮跳过")
                    return False
                self.tap_space()
            return True
        if state == td.STATE_IGNORE:
            self.info_set("宝箱状态", f"忽略：{(info or {}).get('kind', '')}")
        else:
            self.info_set("宝箱状态", "无")
        return False

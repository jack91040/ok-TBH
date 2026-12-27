# -*- coding: utf-8 -*-
"""自动存仓：棕色箱子 INVEN FULL 时打开仓库存东西。

两种用户走不同顺序（由配置 `has_material_depot` 决定）：
- 有材料仓库（DLC 购买，非本体自带）：先存材料仓库（点一次「仓库<背包」按分类自动入库），
  存完仍 FULL 则标记 `_synth_pending`，由 AutoSynthTask 接着合成；
- 只有普通仓库（未购 DLC，最多 2 页）：由 AutoSynthTask 先合成（标记 `_stash_pending`），
  本任务再逐页点普通仓库数字页签 +「仓库<背包」。
"""
import time

from ok import TriggerTask

from src.tasks import tbh_detect as td
from src.tasks.BaseTBHTask import BaseTBHTask


class AutoStashTask(BaseTBHTask, TriggerTask):
    """FULL -> 存仓。有材料仓库：材料仓库一次入库 -> 仍满交合成；仅普通仓库：接管合成后的存仓（逐页）。"""

    _last_stash_ts = 0.0

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "自动存仓"
        self.description = (
            "棕色宝箱 INVEN FULL 时打开仓库存东西。"
            "有材料仓库（DLC 购买，非游戏自带）：先存材料仓库，仍满再通知合成；"
            "只有普通仓库（未购 DLC，最多 2 页）：由合成任务先合成，再逐页存入普通仓库。"
        )
        self.default_config.update({
            "scan_interval": 1.0,
            "cooldown": 20.0,
            "has_material_depot": True,
            "normal_depot_pages": 0,
        })
        self.config_description.update({
            "scan_interval": "检测间隔（秒），默认 1.0。",
            "cooldown": "两次存仓之间的最短间隔（秒），默认 20；防止反复抢前台开菜单。",
            "has_material_depot": (
                "是否已购 DLC、有材料仓库：勾选=先存材料仓库再合成；"
                "取消=只有普通仓库，先合成再存普通仓库。"
            ),
            "normal_depot_pages": (
                "普通仓库页数上限：0=自动按页签检测（未购 DLC 最多 2 页，已购 DLC 实测 5 页）。"
            ),
        })
        self.trigger_interval = 1.0
        self._last_logged_full = False

    def should_trigger(self):
        self.trigger_interval = self._cfg_number("scan_interval", 1.0, 0.2, 10.0)
        return super().should_trigger()

    def _synth_task_enabled(self):
        try:
            from src.tasks.AutoSynthTask import AutoSynthTask
            task = self.get_task_by_class(AutoSynthTask)
            return bool(task is not None and task.enabled)
        except Exception:
            return False

    def run(self):
        state = self.get_chest_state()
        if state is None:
            # 开宝箱任务开着但还没出第一笔检测结果
            self.set_status("存仓状态", "等待自动开宝箱检测")
            return False
        if state != td.STATE_FULL:
            self._last_logged_full = False
            BaseTBHTask._stash_pending = False
            self.set_status("存仓状态", "非满仓")
            return False
        if not self._last_logged_full:
            self._last_logged_full = True

        has_material = self.has_material_depot()
        synth_pending = bool(BaseTBHTask._stash_pending)
        if not has_material:
            # 只有普通仓库：先合成再存仓；合成任务启用时，等它合成完标记 _stash_pending 再存
            if not synth_pending and self._synth_task_enabled():
                self.set_status("存仓状态", "FULL 等待合成任务先处理")
                return False

        now = time.time()
        cooldown = self._cfg_number("cooldown", 20.0, 1.0, 600.0)
        if now - self._last_stash_ts < cooldown and not (not has_material and synth_pending):
            return False
        self._last_stash_ts = now

        if has_material:
            self.set_status("存仓状态", "FULL -> 存材料仓库中")
            self.log_info("棕色箱子 FULL -> 开始存材料仓库（DLC 材料仓库）")
            ok = self.do_stash_flow()
        else:
            pages = int(self._cfg_number("normal_depot_pages", 0, 0, 10))
            self.set_status("存仓状态", "FULL -> 存普通仓库中")
            self.log_info("棕色箱子 FULL -> 开始存普通仓库（逐页）")
            ok = self.do_normal_stash_flow(max_pages=pages)

        self.sleep(0.4)
        rgb2 = self.grab_rgb()
        state2, _ = self.detect_state(rgb2)
        self.publish_chest_state(state2)
        if state2 != td.STATE_FULL:
            BaseTBHTask._stash_pending = False
            self.log_info(f"存仓流程返回 {ok}，FULL 已解除")
            self.set_status("存仓状态", "FULL 已解除")
            return True

        if has_material:
            if self._synth_task_enabled():
                BaseTBHTask._synth_pending = True
                self.log_info(f"存仓流程返回 {ok}，FULL 仍在 -> 标记需要合成")
                self.set_status("存仓状态", "FULL 仍在，等待自动合成")
            else:
                BaseTBHTask._synth_pending = False
                self.log_warning(
                    f"存仓流程返回 {ok}，FULL 仍在（自动合成未启用，材料仓库存不进去；需手动清理背包或启用自动合成）"
                )
                self.set_status("存仓状态", "FULL 仍在（自动合成未启用）")
        else:
            BaseTBHTask._stash_pending = False
            self.log_warning(f"存仓流程返回 {ok}，FULL 仍在（普通仓库已满或没存进去）")
            self.set_status("存仓状态", "FULL 仍在（普通仓库存不进去）")
        return True

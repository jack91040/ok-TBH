# -*- coding: utf-8 -*-
"""TBH 任务共用能力：截图取帧、检测、前台切换、存仓流程、合成流程。"""
import contextlib
import ctypes
import time
from ctypes import wintypes

import cv2
import numpy as np
from ok import BaseTask

from src.tasks import tbh_detect as td

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


class BaseTBHTask(BaseTask):
    """TBH 任务基类。

    坐标以参考分辨率 1940x1784 标定（见 tbh_detect），实际帧按比例换算。
    """

    # 存仓后 FULL 仍在时置 True，交给 AutoSynthTask 接力（有材料仓库：存仓 -> 合成）
    _synth_pending = False
    # 合成后 FULL 仍在时置 True，交给 AutoStashTask 接力（只有普通仓库：合成 -> 存仓）
    _stash_pending = False
    # 宝箱区最近一次检测结果：自动开宝箱开着时由它写入，存仓/合成只读不抓帧
    _chest_state = None
    _chest_state_ts = 0.0

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    def set_status(self, key, value):
        """仅当状态值变化时才写入 info 并打日志，避免每轮检测都刷 info_set。"""
        if self.info_get(key) != value:
            self.info_set(key, value)

    def has_material_depot(self):
        """是否已购 DLC、有材料仓库。

        读 AutoStashTask 的 `has_material_depot` 配置（默认 True）；找不到任务时按有材料仓库处理。
        有材料仓库：先存材料仓库 -> 合成；只有普通仓库：先合成 -> 存普通仓库。
        """
        try:
            from src.tasks.AutoStashTask import AutoStashTask
            task = self.get_task_by_class(AutoStashTask)
            if task is not None:
                return bool(task.config.get("has_material_depot", True))
        except Exception:
            pass
        return True

    # ---------- 截图 / 检测 ----------
    def _find_full(self, rgb, roi_box):
        """在宝箱 ROI 内用 ok-script 的 FeatureSet 匹配 `inven_full` 特征。

        特征来自 ok_templates 的整屏标注（coco_annotations.json），由 generate_templates
        导出到 assets/templates；x/y/width/height 传整帧比例，ROI 坐标由 tbh_detect 换算。
        """
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        h, w = bgr.shape[:2]
        x0, y0, x1, y1 = roi_box
        boxes = self.find_feature(
            td.FULL_FEATURE,
            frame=bgr,
            x=x0 / float(w),
            y=y0 / float(h),
            width=(x1 - x0) / float(w),
            height=(y1 - y0) / float(h),
            threshold=td.FULL_SCORE_MIN,
            limit=1,
        )
        if not boxes:
            return None
        box = boxes[0]
        return box.x, box.y, box.width, box.height, box.confidence

    def grab_rgb(self, refresh=True):
        """抓一帧并转成 RGB ndarray；失败返回 None。"""
        try:
            if refresh:
                self.next_frame()
            frame = self.frame
        except Exception:
            return None
        if frame is None:
            return None
        frame = np.asarray(frame)
        if frame.ndim == 2:
            frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2RGB)
        elif frame.shape[2] == 4:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB)
        else:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return frame

    def detect_state(self, rgb=None, refresh=False):
        if rgb is None:
            rgb = self.grab_rgb(refresh=refresh)
        return td.detect_chest(rgb, self._find_full)

    def publish_chest_state(self, state):
        """记录最近一次宝箱区检测结果，供其它任务读取（不抓帧）。"""
        BaseTBHTask._chest_state = state
        BaseTBHTask._chest_state_ts = time.time()

    _chest_enabled_cache = (0.0, False)

    def _chest_task_enabled(self):
        """自动开宝箱任务是否启用（2 秒缓存，避免每秒都查任务表刷 debug 日志）。"""
        now = time.time()
        ts, val = BaseTBHTask._chest_enabled_cache
        if now - ts < 2.0:
            return val
        try:
            from src.tasks.AutoChestTask import AutoChestTask
            task = self.get_task_by_class(AutoChestTask)
            val = bool(task is not None and task.enabled)
        except Exception:
            val = False
        BaseTBHTask._chest_enabled_cache = (now, val)
        return val

    def get_chest_state(self):
        """取宝箱区状态。

        自动开宝箱开着：只读它写入的共享检测结果，不自己抓帧（它还没检测过则返回 None）。
        自动开宝箱没开：自己抓帧检测，保证三个任务各自可独立工作。
        """
        if self._chest_task_enabled():
            return BaseTBHTask._chest_state
        rgb = self.grab_rgb()
        state, _info = self.detect_state(rgb)
        self.publish_chest_state(state)
        return state

    def _shape(self):
        try:
            frame = self.frame
            if frame is not None:
                return frame.shape
        except Exception:
            pass
        return (int(self.height), int(self.width), 3)

    # ---------- 前台 / 输入 ----------
    def _hwnd_window(self):
        try:
            return self.hwnd
        except Exception:
            return None

    def _raw_hwnd(self):
        hw = self._hwnd_window()
        if hw is None:
            return 0
        return int(getattr(hw, "hwnd", 0) or 0)

    @staticmethod
    def _get_cursor():
        p = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(p))
        return p.x, p.y

    @staticmethod
    def _force_fg_win32(target):
        """AttachThreadInput 绕前景锁把 target 拉到前台。"""
        if not target or user32.GetForegroundWindow() == target:
            return bool(target)
        cur = kernel32.GetCurrentThreadId()
        fg = user32.GetForegroundWindow()
        a = user32.GetWindowThreadProcessId(fg, None)
        b = user32.GetWindowThreadProcessId(target, None)
        user32.AttachThreadInput(cur, a, True)
        user32.AttachThreadInput(cur, b, True)
        user32.ShowWindow(target, 5)
        user32.SetForegroundWindow(target)
        user32.BringWindowToTop(target)
        user32.AttachThreadInput(cur, b, False)
        user32.AttachThreadInput(cur, a, False)
        time.sleep(0.10)
        if user32.GetForegroundWindow() == target:
            return True
        user32.keybd_event(0x12, 0, 0, 0)
        time.sleep(0.02)
        user32.keybd_event(0x12, 0, 2, 0)
        time.sleep(0.05)
        user32.SetForegroundWindow(target)
        time.sleep(0.10)
        return user32.GetForegroundWindow() == target

    def ensure_foreground(self):
        hw = self._hwnd_window()
        if hw is None:
            return False
        try:
            if hw.is_foreground():
                return True
            hw.bring_to_front()
            time.sleep(0.15)
            if hw.is_foreground():
                return True
        except Exception:
            pass
        raw = self._raw_hwnd()
        if raw and self._force_fg_win32(raw):
            return True
        try:
            return bool(hw.is_foreground())
        except Exception:
            return False

    @contextlib.contextmanager
    def foreground_session(self):
        """把 TBH 拉到前台执行操作；结束后恢复光标与原来的前台窗口。"""
        prev_fg = user32.GetForegroundWindow()
        prev_cursor = self._get_cursor()
        switched = False
        try:
            hw = self._hwnd_window()
            already = False
            try:
                already = bool(hw is not None and hw.is_foreground())
            except Exception:
                already = False
            if not already:
                switched = self.ensure_foreground()
            yield self._is_foreground()
        finally:
            try:
                user32.SetCursorPos(*prev_cursor)
            except Exception:
                pass
            if switched and prev_fg and user32.IsWindow(prev_fg):
                try:
                    if user32.GetForegroundWindow() != prev_fg:
                        self._force_fg_win32(int(prev_fg))
                except Exception:
                    pass

    def _is_foreground(self):
        hw = self._hwnd_window()
        try:
            return bool(hw is not None and hw.is_foreground())
        except Exception:
            raw = self._raw_hwnd()
            return bool(raw and user32.GetForegroundWindow() == raw)

    def click_ref(self, x, y, after_sleep=0.0, down_time=0.05, frame=None):
        """按参考坐标点击（内部换算到当前帧像素）。需在前台会话内调用。

        换算带窗口缩放与布局偏移（见 tbh_detect.frame_point）；目标若落在当前帧外
        （缩放后游戏把界面挪出了窗口）直接跳过并告警，避免点到别的按钮。
        """
        if frame is None:
            try:
                frame = self.frame
            except Exception:
                frame = None
        if frame is not None:
            arr = np.asarray(frame)
            px, py = td.frame_point(arr, x, y)
            h, w = arr.shape[:2]
            if px < 0 or py < 0 or px >= w or py >= h:
                self.log_warning(f"click_ref({x},{y}) 换算后 ({px},{py}) 在画面 {w}x{h} 之外，跳过本次点击")
                return False
        else:
            px, py = td.scale_point(self._shape(), x, y)
        try:
            return bool(self.click(px, py, down_time=down_time, after_sleep=after_sleep))
        except Exception as e:
            self.log_warning(f"click_ref({x},{y}) 失败: {e}")
            return False

    def tap_tab(self):
        try:
            return bool(self.send_key("tab", down_time=0.05))
        except Exception as e:
            self.log_warning(f"send tab 失败: {e}")
            return False

    def tap_space(self):
        try:
            return bool(self.send_key("space", down_time=0.04))
        except Exception as e:
            self.log_warning(f"send space 失败: {e}")
            return False

    # ---------- 菜单辅助（需在前台会话内调用） ----------
    def _close_menu(self):
        rgb = self.grab_rgb()
        if not td.menu_on(rgb):
            return True
        self.tap_tab()
        self.sleep(0.4)
        return not td.menu_on(self.grab_rgb())

    def _open_cube(self):
        rgb = self.grab_rgb()
        if rgb is None:
            return None
        if not td.menu_on(rgb):
            self.tap_tab()
            self.sleep(0.5)
            rgb = self.grab_rgb()
        if not td.menu_on(rgb):
            self.log_warning("合成：TAB 后菜单没打开")
            return None
        if td.cube_on(rgb):
            return rgb
        for attempt in (1, 2):
            self.click_ref(*td.MENU_CUBE_BTN, after_sleep=0.6)
            rgb = self.grab_rgb()
            if td.cube_on(rgb):
                return rgb
            self.log_info(f"合成：点魔方按钮后面板没打开（第{attempt}次）")
        self.log_warning("合成：魔方面板打开失败")
        return None

    def _reopen_cube(self):
        if not self._close_menu():
            self.log_warning("合成：TAB 关不掉菜单，无法重开魔方")
            return False
        self.sleep(0.2)
        return self._open_cube() is not None

    # ---------- 存仓流程 ----------
    def _open_depot_panel(self):
        """确保 TAB 菜单和仓库面板开着；成功返回当前帧，失败返回 None。需在前台会话内调用。"""
        rgb = self.grab_rgb()
        if rgb is None:
            return None
        if not td.menu_on(rgb):
            self.tap_tab()
            self.sleep(0.5)
            rgb = self.grab_rgb()
        if not td.menu_on(rgb):
            self.log_warning("存仓：TAB 后菜单没打开")
            return None
        if td.depot_on(rgb):
            return rgb
        for attempt in (1, 2):
            self.click_ref(*td.MENU_DEPOT_BTN, after_sleep=0.8)
            rgb = self.grab_rgb()
            if td.depot_on(rgb):
                return rgb
            self.log_warning(f"存仓：点仓库按钮后仓库面板没打开（第{attempt}次）")
        self.log_warning("存仓：仓库面板打开失败")
        return None

    def do_stash_flow(self):
        """TAB 开菜单 -> 点仓库 -> 确保停在材料仓库页 -> 点一次材料仓库的「仓库 < 背包」-> TAB 关菜单。

        材料仓库是游戏 DLC 购买的内容（非本体自带）。仓库面板会记住上次停留的页签：
        如果停在普通仓库数字页（或玩家/其他流程刚点过数字页签），必须先点左上的材料仓库图标切回去，
        否则「仓库<背包」会把背包里的装备一起倒进普通仓库，FULL 直接解除、合成永远轮不到。
        未购 DLC 只有普通仓库（最多 2 页），走 do_normal_stash_flow。
        """
        with self.foreground_session() as fg:
            if not fg:
                self.log_warning("存仓：拉不到 TBH 前台")
                return False
            try:
                rgb = self._open_depot_panel()
                if rgb is None:
                    return False
                if not td.depot_material_selected(rgb):
                    self.log_info(
                        f"存仓：仓库面板当前停在普通仓库第 {td.depot_selected_page(rgb)} 页，先点材料仓库图标切回"
                    )
                    self.click_ref(*td.DEPOT_MATERIAL_TAB, after_sleep=0.7)
                    rgb = self.grab_rgb()
                    if not td.depot_material_selected(rgb):
                        self.log_warning(
                            "存仓：点材料仓库图标后仍没切到材料仓库页，放弃本次存仓（避免误存普通仓库）"
                        )
                        return False
                self.click_ref(*td.DEPOT_STASH_BTN, after_sleep=0.8)
                self.log_info("存仓：已点材料仓库「仓库<背包」（DLC 材料仓库，一次自动归入各分类页）")
                return True
            finally:
                try:
                    if td.menu_on(self.grab_rgb()):
                        self.tap_tab()
                        self.sleep(0.3)
                except Exception:
                    pass

    def do_normal_stash_flow(self, max_pages=0):
        """只有普通仓库（未购 DLC）时的存仓：逐页点数字页签 ->「仓库<背包」。

        - 页数按页签自动检测（不买 DLC 最多 2 页；买 DLC 实测 5 页），max_pages>0 时限制上限；
        - 已满（49/49）的页跳过；
        - 仓库面板打开时宝箱区被遮住看不到 FULL，所以中途不判满仓，逐页存完再由调用方检测。
        返回实际点过「仓库<背包」的页数；-1 表示流程没跑起来。
        """
        pages_cap = td.DEPOT_TAB_MAX_PAGES
        try:
            configured = int(max_pages or 0)
        except Exception:
            configured = 0
        if configured > 0:
            pages_cap = max(1, min(td.DEPOT_TAB_MAX_PAGES, configured))

        stashed_pages = 0
        with self.foreground_session() as fg:
            if not fg:
                self.log_warning("存仓：拉不到 TBH 前台")
                return -1
            try:
                rgb = self._open_depot_panel()
                if rgb is None:
                    return -1
                pages = td.depot_normal_pages(rgb, max_pages=pages_cap)
                if pages <= 0:
                    self.log_warning("存仓：普通仓库数字页签一个都没认出来，放弃")
                    return -1
                total_cells = td.depot_page_cells()
                for idx in range(1, pages + 1):
                    if not td.depot_tab_selected(rgb, idx):
                        self.click_ref(*td.depot_tab_point(idx), after_sleep=0.55)
                        rgb = self.grab_rgb()
                        if not td.depot_tab_selected(rgb, idx):
                            self.log_warning(f"存仓：点普通仓库第 {idx} 页页签后没切过去，跳过")
                            continue
                    filled = td.depot_page_filled_cells(rgb)
                    if filled >= total_cells:
                        self.log_info(f"存仓：普通仓库第 {idx}/{pages} 页已满（{filled}/{total_cells}），跳过")
                        continue
                    self.click_ref(*td.DEPOT_STASH_BTN, after_sleep=0.8)
                    stashed_pages += 1
                    rgb = self.grab_rgb()
                    filled2 = td.depot_page_filled_cells(rgb)
                    self.log_info(
                        f"存仓：普通仓库第 {idx}/{pages} 页已点「仓库<背包」"
                        f"（{filled}/{total_cells} -> {filled2}/{total_cells}）"
                    )
                if stashed_pages == 0:
                    self.log_warning("存仓：普通仓库所有页都满了或没切对页，没有存入")
                return stashed_pages
            finally:
                try:
                    if td.menu_on(self.grab_rgb()):
                        self.tap_tab()
                        self.sleep(0.3)
                except Exception:
                    pass

    # ---------- 合成流程 ----------
    def _cfg_number(self, key, default, minimum, maximum):
        try:
            value = float(self.config.get(key, default))
        except Exception:
            value = float(default)
        return max(minimum, min(maximum, value))

    def do_synth_flow(self):
        """FULL 且存仓后仍满时的合成：开魔方 -> 循环[清空 -> 自动填充 -> 合成]直到凑不满 9 件。

        点合成后每秒轮询一次，最多等 merge_wait_seconds（默认 15s）；超时则关掉重开魔方重试。
        返回成功合成次数；-1 表示流程没跑起来。
        """
        poll_interval = self._cfg_number("merge_poll_interval", 1.0, 0.2, 5.0)
        wait_max = self._cfg_number("merge_wait_seconds", 15.0, 1.0, 60.0)
        max_rounds = int(self._cfg_number("max_rounds", 12, 1, 100))
        reopen_max = int(self._cfg_number("reopen_retries", 2, 0, 10))

        rounds = 0
        with self.foreground_session() as fg:
            if not fg:
                self.log_warning("合成：拉不到 TBH 前台")
                return -1
            try:
                if self._open_cube() is None:
                    return -1
                stopped = False
                reopen_fails = 0
                while rounds < max_rounds:
                    # 0) 先清空九宫格（合成后剩的那件不清掉会挡住低品质装备）
                    self.click_ref(*td.CUBE_CLEAR_BTN, after_sleep=0.25)
                    # 1) 自动填充：等合成按钮亮起（最多 1.5s）；不亮 = 凑不满 9 件
                    self.click_ref(*td.CUBE_AUTOFILL_BTN)
                    ready = False
                    rgb = None
                    deadline = time.time() + 1.5
                    while time.time() < deadline:
                        self.sleep(0.15)
                        rgb = self.grab_rgb()
                        if rgb is not None and td.cube_merge_ready(rgb):
                            ready = True
                            break
                    if not ready:
                        filled = td.cube_filled_cells(rgb) if rgb is not None else -1
                        self.log_info(
                            f"合成：自动填充后仅 {filled}/9 件、合成按钮不可用，本轮结束（共合成 {rounds} 次）"
                        )
                        stopped = True
                        break

                    # 2) 点合成：每秒轮询一次是否出结果，最多等 wait_max 秒
                    filled = td.cube_filled_cells(rgb)
                    self.click_ref(*td.CUBE_MERGE_BTN)
                    t0 = time.time()
                    self.log_info(f"合成：第 {rounds + 1} 次点击合成（已填 {filled}/9 件），等待结果")
                    done_rgb = None
                    last_rgb = None
                    while time.time() - t0 < wait_max:
                        self.sleep(poll_interval)
                        cur = self.grab_rgb()
                        if cur is None:
                            continue
                        last_rgb = cur
                        if td.cube_merge_done(cur):
                            done_rgb = cur
                            break
                    if done_rgb is not None:
                        rounds += 1
                        reopen_fails = 0
                        left = td.cube_filled_cells(done_rgb)
                        self.log_info(f"合成：第 {rounds} 次完成，耗时 {time.time() - t0:.1f}s（格内剩 {left} 件）")
                        continue

                    # 15s 还没出结果：关掉合成框重新打开再试
                    now_filled = td.cube_filled_cells(last_rgb) if last_rgb is not None else -1
                    self.log_warning(
                        f"合成：第 {rounds + 1} 次等 {wait_max:.0f}s 仍未完成（格内 {now_filled} 件），关闭重开魔方再试"
                    )
                    reopen_fails += 1
                    if reopen_fails > reopen_max:
                        self.log_warning(f"合成：已连续重开 {reopen_max} 次仍卡住，本轮放弃（共合成 {rounds} 次）")
                        break
                    if not self._reopen_cube():
                        self.log_warning(f"合成：重开魔方失败，本轮结束（共合成 {rounds} 次）")
                        break

                if not stopped and rounds >= max_rounds:
                    self.log_info(f"合成：达到单轮上限 {max_rounds} 次，先停下（可能还有可合成装备）")
                return rounds
            finally:
                try:
                    if td.menu_on(self.grab_rgb()):
                        self.tap_tab()
                        self.sleep(0.3)
                except Exception:
                    pass

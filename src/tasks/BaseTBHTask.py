# -*- coding: utf-8 -*-
"""TBH 任务共用能力：截图取帧、检测、前台切换、存仓流程、合成流程。"""
import contextlib
import ctypes
import os
import time
from ctypes import wintypes

import cv2
import numpy as np
from ok import BaseTask

from src.tasks import tbh_detect as td

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

FULL_TMPL_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "assets", "full2.png")
)


class BaseTBHTask(BaseTask):
    """TBH 任务基类。

    坐标以参考分辨率 1940x1784 标定（见 tbh_detect），实际帧按比例换算。
    """

    # 存仓后 FULL 仍在时置 True，交给 AutoSynthTask 接力
    _synth_pending = False

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._full_tmpl = None

    # ---------- 截图 / 检测 ----------
    def _template(self):
        if self._full_tmpl is None and os.path.exists(FULL_TMPL_PATH):
            self._full_tmpl = cv2.imread(FULL_TMPL_PATH)  # BGR
        return self._full_tmpl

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
        return td.detect_chest(rgb, self._template())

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

    def click_ref(self, x, y, after_sleep=0.0, down_time=0.05):
        """按参考坐标点击（内部换算到当前帧像素）。需在前台会话内调用。"""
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
    def do_stash_flow(self):
        """TAB 开菜单 -> 点仓库 -> 点一次「仓库 < 背包」-> TAB 关菜单。"""
        with self.foreground_session() as fg:
            if not fg:
                self.log_warning("存仓：拉不到 TBH 前台")
                return False
            try:
                rgb = self.grab_rgb()
                if rgb is None:
                    return False
                if not td.menu_on(rgb):
                    self.tap_tab()
                    self.sleep(0.5)
                    rgb = self.grab_rgb()
                if not td.menu_on(rgb):
                    self.log_warning("存仓：TAB 后菜单没打开")
                    return False
                if not td.depot_on(rgb):
                    self.click_ref(*td.MENU_DEPOT_BTN, after_sleep=0.8)
                    rgb = self.grab_rgb()
                    if not td.depot_on(rgb):
                        self.log_warning("存仓：点仓库按钮后仓库面板没打开，重试一次")
                        self.click_ref(*td.MENU_DEPOT_BTN, after_sleep=0.8)
                        rgb = self.grab_rgb()
                        if not td.depot_on(rgb):
                            self.log_warning("存仓：仓库面板打开失败")
                            return False
                self.click_ref(*td.DEPOT_STASH_BTN, after_sleep=0.8)
                self.log_info("存仓：已点「仓库<背包」（一次自动归入各分类页）")
                return True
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

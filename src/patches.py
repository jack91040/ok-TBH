"""项目级运行时补丁：不动 ok-script 依赖，只放宽窗口位置检查。

TBH 窗口 1940x1784 比本机屏幕高度 (1440) 还高，而 ok-script 的
is_window_in_screen_bounds 要求窗口整体（+-20px 容差）落在某个显示器内，
所以 pos_valid 永远为 False，F9 启动执行器会一直卡在
"窗口被最小化或在屏幕外" 直到超时。

这里只改判定口径：窗口与任一显示器有交集就算位置有效（后台抓帧并不要求
窗口完整可见）。升级 ok-script 后需要回来复核这个补丁是否仍然必要。
"""

from ok.device.capture_methods import bitblt as _bitblt
from ok.device.capture_methods import bitblt_utils as _bu
from ok.device.capture_methods import hwnd_window
from ok.device.interaction_methods import pynput as _pynput


def _window_intersects_monitor(window_left, window_top, window_width, window_height, monitors_bounds):
    window_right = window_left + window_width
    window_bottom = window_top + window_height
    for monitor_left, monitor_top, monitor_right, monitor_bottom in monitors_bounds:
        if (window_left < monitor_right and window_right > monitor_left
                and window_top < monitor_bottom and window_bottom > monitor_top):
            return True
    return False


def apply_window_patch():
    """放宽 hwnd_window 的屏幕范围判定（运行时替换，不写 .venv）。"""
    hwnd_window.is_window_in_screen_bounds = _window_intersects_monitor


_orig_pynput_init = _pynput.PynputInteraction.__init__


def _pynput_init_keep_on_top(self, capture, hwnd_window, keep_on_top=None):
    # 挂机时 TBH 不应要求一直保持前台：截图用后台 BitBlt_RenderFull 可行，
    # 真正点击/按键前由任务自己的 foreground_session() 临时切前台再切回。
    _orig_pynput_init(self, capture, hwnd_window, keep_on_top=True)


def apply_background_patch():
    """让 Pynput 交互不再要求游戏窗口常驻前台（等同框架的 keep_on_top 模式）。"""
    _pynput.PynputInteraction.__init__ = _pynput_init_keep_on_top


def _capture_by_bitblt_memdc(context, hwnd, width, height, x, y, render_full_content):
    """修 ok-script BitBlt_RenderFull 让 TBH 透明背景闪黑底的问题。

    原实现把 PrintWindow(PW_RENDERFULLCONTENT) 直接画到 GetWindowDC 的 DC 上，
    对透明背景的 layered 窗口每次都会把透明区域瞬间变成黑底（游戏频闪，频率
    跟随任务取帧间隔）。改成标准写法：先把位图选进 compatible_dc（内存 DC），
    再让 PrintWindow 直接画进内存 DC；非 render_full 继续走原生 BitBlt。
    """
    if hwnd <= 0 or width <= 0 or height <= 0:
        _bu.logger.error(f'capture_by_bitblt invalid params: hwnd={hwnd}, w={width}, h={height}')
        return None
    if not render_full_content:
        frame = _bu._native_frame(context, hwnd, width, height, x, y)
        if frame is not None:
            return frame
    try:
        if context.last_hwnd != hwnd or context.last_height != height or context.last_width != width:
            if context.last_hwnd > 0:
                _bu.clean_up_bitblt(context)
            context.last_hwnd = hwnd
            context.window_dc = _bu.win32gui.GetWindowDC(hwnd)
            context.dc_object = _bu.win32ui.CreateDCFromHandle(context.window_dc)
            context.compatible_dc = context.dc_object.CreateCompatibleDC()
            context.bitmap = _bu.win32ui.CreateBitmap()
            context.bitmap.CreateCompatibleBitmap(context.dc_object, width, height)
            context.last_width = width
            context.last_height = height
        context.compatible_dc.SelectObject(context.bitmap)
        if render_full_content:
            _bu.ctypes.windll.user32.PrintWindow(
                hwnd, context.compatible_dc.GetSafeHdc(), _bu.PW_RENDERFULLCONTENT)
        else:
            context.compatible_dc.BitBlt(
                (0, 0), (width, height), context.dc_object, (x, y), _bu.win32con.SRCCOPY)
        image = _bu.np.frombuffer(context.bitmap.GetBitmapBits(True), dtype=_bu.np.uint8)
    except Exception as e:
        _bu.logger.warning(f'capture_by_bitblt exception: {e}')
        _bu.clean_up_bitblt(context)
        return None
    return image.reshape(height, width, _bu.BGRA_CHANNEL_COUNT)


def apply_bitblt_patch():
    """把 BitBlt_RenderFull 的 PrintWindow 目标从窗口 DC 改到内存 DC（运行时替换）。"""
    _bu.capture_by_bitblt = _capture_by_bitblt_memdc
    _bitblt.capture_by_bitblt = _capture_by_bitblt_memdc


def apply_all():
    """应用所有 tbh-auto 运行时补丁（入口启动时调用一次）。"""
    apply_window_patch()
    apply_background_patch()
    apply_bitblt_patch()

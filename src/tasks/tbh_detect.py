# -*- coding: utf-8 -*-
"""TBH 画面检测（纯函数，不依赖 ok 框架，可离线用截图测试）。

约定：
- 输入 frame 为 RGB ndarray（ok 框架抓到的通常是 BGR，由任务层先转 RGB）。
- 所有坐标常量按参考分辨率 1940x1784 标定，实际帧按宽高比例缩放。
- 帧尺寸与参考一致时，行为与早先独立脚本 tbh_auto_chest.py 完全一致。
"""
import cv2
import numpy as np

REF_W, REF_H = 1940, 1784

# ---------- 宝箱区（棕色箱子状态指示） ----------
ROI = (820, 1420, 1110, 1565)
BRIGHT_THR = 60
PIXEL_MIN = 1500
BOX_W_MIN = 55
BOX_H_MIN = 50
FILL_MIN = 0.55
WHITE_RATIO_MIN = 0.55
BROWN_RATIO_MAX = 0.35
BROWN_MIN = 800
BLUE_MIN = 1800
FULL_SCORE_MIN = 0.75
FULL_BLUE_RATIO = 0.10

# ---------- 菜单 / 仓库 / 魔方（参考坐标，点击前经 scale_point 换算） ----------
MENU_PANEL_BOX = (700, 330, 1270, 1340)
DEPOT_PANEL_BOX = (0, 500, 640, 1350)
CUBE_PANEL_BOX = (1300, 500, 1935, 1340)
PANEL_NONBLACK_MIN = 0.30

MENU_DEPOT_BTN = (705, 1290)
DEPOT_STASH_BTN = (415, 1305)

MENU_CUBE_BTN = (985, 1290)
CUBE_AUTOFILL_BTN = (1490, 1062)
CUBE_CLEAR_BTN = (1468, 962)
CUBE_MERGE_BTN = (1755, 1065)
CUBE_MERGE_ROI = (1665, 1035, 1845, 1095)
CUBE_MERGE_BR_MIN = 20.0
CUBE_GRID_COLS = ((1498, 1561), (1578, 1641), (1658, 1721))
CUBE_GRID_ROWS = ((756, 819), (836, 899), (916, 979))
CUBE_CELL_FILL_MIN = 0.08

STATE_EMPTY = "empty"
STATE_CHEST = "chest"     # 棕色普通箱子，可 Space 开
STATE_FULL = "full"       # 棕色箱子 INVEN FULL：满仓
STATE_IGNORE = "ignore"   # 蓝色箱子、特效、蓝 FULL 等非目标

_CUBE_COLS = ((1498, 1561), (1578, 1641), (1658, 1721))


def scale_factors(shape):
    h, w = shape[:2]
    return w / float(REF_W), h / float(REF_H)


def scale_box(shape, box):
    sx, sy = scale_factors(shape)
    x0, y0, x1, y1 = box
    h, w = shape[:2]
    return (
        max(0, int(round(x0 * sx))),
        max(0, int(round(y0 * sy))),
        min(w, int(round(x1 * sx))),
        min(h, int(round(y1 * sy))),
    )


def scale_point(shape, x, y):
    sx, sy = scale_factors(shape)
    return int(round(x * sx)), int(round(y * sy))


def block_features(reg, mask):
    """在亮像素 mask 内统计棕/蓝/白像素数。reg 为 int16 RGB。"""
    r = reg[:, :, 0][mask].astype(np.int16)
    g = reg[:, :, 1][mask].astype(np.int16)
    b = reg[:, :, 2][mask].astype(np.int16)
    brown = int(((r > 70) & ((r - b) > 35) & (g < r)).sum())
    blue = int(((b - r > 30) & (b > 120)).sum())
    white = int((np.minimum(np.minimum(r, g), b) > 170).sum())
    return white, brown, blue


def scan_full(rgb, tmpl_bgr, shape):
    """在宝箱 ROI 内扫 FULL 模板。tmpl_bgr 为参考分辨率下的 BGR 模板。
    返回 (is_full, info)；info['kind'] 为 brown_full / blue_full。"""
    if tmpl_bgr is None:
        return False, None
    x0, y0, x1, y1 = scale_box(shape, ROI)
    th, tw = tmpl_bgr.shape[:2]
    sx, sy = scale_factors(shape)
    if abs(sx - 1.0) > 1e-3 or abs(sy - 1.0) > 1e-3:
        nw, nh = max(1, int(round(tw * sx))), max(1, int(round(th * sy)))
        tmpl = cv2.resize(tmpl_bgr, (nw, nh))
        th, tw = tmpl.shape[:2]
    else:
        tmpl = tmpl_bgr
    roi = rgb[y0:y1, x0:x1]
    if roi.shape[0] < th or roi.shape[1] < tw:
        return False, None
    roi_bgr = cv2.cvtColor(roi, cv2.COLOR_RGB2BGR)
    res = cv2.matchTemplate(roi_bgr, tmpl, cv2.TM_CCOEFF_NORMED)
    _min_v, max_v, _min_l, max_l = cv2.minMaxLoc(res)
    if max_v < FULL_SCORE_MIN:
        return False, None
    bx, by = x0 + int(max_l[0]), y0 + int(max_l[1])
    reg = rgb[by:by + th, bx:bx + tw].astype(np.int16)
    if reg.size == 0:
        return False, None
    R, G, B = reg[:, :, 0], reg[:, :, 1], reg[:, :, 2]
    blue = int(((B - R > 30) & (B > 120)).sum())
    info = {
        "x": bx, "y": by, "w": tw, "h": th, "score": round(float(max_v), 3),
        "blue_ratio": round(blue / float(th * tw), 3),
    }
    if info["blue_ratio"] >= FULL_BLUE_RATIO:
        info["kind"] = "blue_full"
        return True, info
    info["kind"] = "brown_full"
    return True, info


def detect_chest(rgb, tmpl_bgr=None):
    """返回 (state, info)。state: empty / chest / full / ignore。"""
    if rgb is None:
        return STATE_EMPTY, None
    shape = rgb.shape
    sx, sy = scale_factors(shape)
    ar = max(sx * sy, 1e-6)  # 像素计数阈值随面积缩放

    is_full, full_info = scan_full(rgb, tmpl_bgr, shape)
    if is_full:
        if full_info.get("kind") == "brown_full":
            return STATE_FULL, full_info
        return STATE_IGNORE, full_info

    x0, y0, x1, y1 = scale_box(shape, ROI)
    reg = rgb[y0:y1, x0:x1].astype(np.int16)
    if reg.size == 0:
        return STATE_EMPTY, None
    mask = (reg.max(axis=2) > BRIGHT_THR).astype(np.uint8)
    pixel_min = max(1, int(round(PIXEL_MIN * ar)))
    if int(mask.sum()) < pixel_min:
        return STATE_EMPTY, None
    num, labels, stats, _cent = cv2.connectedComponentsWithStats(mask, connectivity=8)
    w_min = max(1, int(round(BOX_W_MIN * sx)))
    h_min = max(1, int(round(BOX_H_MIN * sy)))
    brown_min = max(1, int(round(BROWN_MIN * ar)))
    blue_min = max(1, int(round(BLUE_MIN * ar)))
    found_ignore = None
    for i in range(1, num):
        x, y, w, h, area = [int(v) for v in stats[i]]
        if area < pixel_min or w < w_min or h < h_min:
            continue
        fill = area / float(w * h)
        if fill < FILL_MIN:
            continue
        m = labels == i
        white, brown, blue = block_features(reg, m)
        info = {
            "x": x0 + x, "y": y0 + y, "w": w, "h": h, "area": area,
            "fill": round(fill, 3), "white": white, "brown": brown, "blue": blue,
        }
        white_ratio = white / float(area)

        # 蓝色箱（关卡宝箱）：只要蓝色占主导就忽略
        if blue >= blue_min:
            found_ignore = found_ignore or ("blue", info)
            continue

        # 棕色箱子（正常）：白底 + 棕色图标，棕占比不能太高（防橙红特效）
        brown_ratio = brown / float(area)
        if (white_ratio >= WHITE_RATIO_MIN and brown >= brown_min
                and brown_ratio <= BROWN_RATIO_MAX):
            info["kind"] = "brown"
            return STATE_CHEST, info

        if white_ratio >= WHITE_RATIO_MIN:
            found_ignore = found_ignore or ("white_unknown", info)

    if found_ignore:
        return STATE_IGNORE, {"kind": found_ignore[0], **found_ignore[1]}
    return STATE_EMPTY, None


# ---------- 菜单 / 面板状态 ----------
def region_nonblack(rgb, box):
    if rgb is None:
        return 0.0
    x0, y0, x1, y1 = scale_box(rgb.shape, box)
    reg = rgb[y0:y1, x0:x1]
    if reg.size == 0:
        return 0.0
    return float((reg.max(axis=2) > 30).mean())


def panel_on(rgb, box):
    return rgb is not None and region_nonblack(rgb, box) >= PANEL_NONBLACK_MIN


def menu_on(rgb):
    return panel_on(rgb, MENU_PANEL_BOX)


def depot_on(rgb):
    return panel_on(rgb, DEPOT_PANEL_BOX)


def cube_on(rgb):
    return panel_on(rgb, CUBE_PANEL_BOX)


# ---------- 魔方（九宫格 / 合成按钮） ----------
def cube_filled_cells(rgb):
    """九宫格里有装备的格子数（0~9）。"""
    if rgb is None:
        return 0
    sx, sy = scale_factors(rgb.shape)
    n = 0
    for y0, y1 in CUBE_GRID_ROWS:
        for x0, x1 in _CUBE_COLS:
            px0 = int(round(x0 * sx)) + 4
            px1 = int(round(x1 * sx)) - 4
            py0 = int(round(y0 * sy)) + 4
            py1 = int(round(y1 * sy)) - 4
            reg = rgb[py0:py1, px0:px1]
            if reg.size == 0:
                continue
            if float((reg.max(axis=2) > 100).mean()) >= CUBE_CELL_FILL_MIN:
                n += 1
    return n


def cube_merge_ready(rgb):
    """合成按钮是否亮起（蓝色）可点。"""
    if rgb is None:
        return False
    x0, y0, x1, y1 = scale_box(rgb.shape, CUBE_MERGE_ROI)
    reg = rgb[y0:y1, x0:x1]
    if reg.size == 0:
        return False
    mean = reg.reshape(-1, 3).mean(axis=0)
    return float(mean[2] - mean[0]) >= CUBE_MERGE_BR_MIN


def cube_merge_done(rgb):
    """合成已出结果：按钮变灰 且 九宫格从 9 件变少（正常剩 1 件）。"""
    return (not cube_merge_ready(rgb)) and cube_filled_cells(rgb) < 9

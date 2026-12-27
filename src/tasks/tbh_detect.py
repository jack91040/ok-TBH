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

# ---------- 窗口缩放 / 布局偏移 ----------
# 游戏「窗口缩放」有 1x / 1.25x / 1.5x / 2x / 3x 五档，窗口越小帧越小，UI 与参考
# 分辨率成比例，按帧尺寸比例换算即可。但部分「缩放 × 系统 DPI」组合下（实测
# 3x + 150% DPI 副屏）游戏会把世界 UI 层整体水平挪位（实测左移 191 参考像素），
# 此时按比例换算的坐标会全部偏掉。底部战斗条带在战斗/菜单/仓库/魔方/设置各页面
# 都可见且尺寸固定（参考 x 604..1332），用它的左边缘当锚点实测水平偏移。
STRIP_LEFT_REF = 604          # 底部战斗条带左边缘（参考 x）
STRIP_WIDTH_REF = 728         # 条带宽度（参考 x），用作测量是否可信的校验
STRIP_BAND = (1500, 1700)     # 测量用的行带（参考 y），落在各面板下方的纯条带区
STRIP_COL_MIN = 0.03          # 列内非黑像素占比 ≥ 该值才算条带
LAYOUT_OFFSET_TOL = 3         # 小于该像素的偏移视为正常取整误差

_offset_cache = [None, 0, 0]  # 最近一次测量的 (frame, ox, oy)，同一帧重复调用直接命中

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
FULL_FEATURE = "inven_full"   # ok_templates 里标注的 FULL 特征名
FULL_SCORE_MIN = 0.75
FULL_BLUE_RATIO = 0.10

# ---------- 白卡片宝箱（高等级地图的两种新样式） ----------
# 宝箱掉在地上都是白色圆角卡片：上半是图标、下半是圆点。不同地图背景色不同
# （普通图偏黑、高级图是亮红地形），所以不能靠"亮像素连通域"直接抠，
# 要用白色像素定位卡片本身，再按卡片内的图标区分。
CARD_WHITE_MIN = 170          # min(R,G,B) > 170 视为白色卡片像素
CARD_AREA_MIN = 1300          # 参考分辨率下白色连通域最小像素数
CARD_W_MIN, CARD_H_MIN = 55, 35
CARD_W_MAX, CARD_H_MAX = 260, 180
CARD_FILL_MIN, CARD_FILL_MAX = 0.50, 0.92
CARD_ASPECT_MIN, CARD_ASPECT_MAX = 1.15, 2.00
CARD_ICON_MIN = 500           # 参考分辨率下卡片内非白图标像素下限
CARD_DARK_MIN = 200           # 参考分辨率下卡片内暗色描边像素下限

# ---------- 菜单 / 仓库 / 魔方（参考坐标，点击前经 frame_point 换算） ----------
MENU_PANEL_BOX = (700, 330, 1270, 1340)
DEPOT_PANEL_BOX = (0, 500, 640, 1350)
CUBE_PANEL_BOX = (1300, 500, 1935, 1340)
PANEL_NONBLACK_MIN = 0.25

# 底部 6 个圆形按钮中心实测（参考坐标，跨 1x/1.25x/2x/3x 一致）：
# 背包 725、符文 823、M 921、魔方 1019、任务 1117、蓝球 1215，y≈1281
MENU_DEPOT_BTN = (725, 1281)
DEPOT_STASH_BTN = (415, 1305)

# 仓库面板左侧：最左是材料仓库图标（DLC），右边是普通仓库的数字页签 1..5
DEPOT_MATERIAL_TAB = (73, 613)   # 绿色材料仓库图标中心（实测 bbox 42..105 x 596..631）
DEPOT_TAB_X0 = 145        # 数字页签 1 的中心 x
DEPOT_TAB_DX = 72         # 相邻页签间距
DEPOT_TAB_Y = 620
DEPOT_TAB_HALF_W = 34
DEPOT_TAB_HALF_H = 40
DEPOT_TAB_MAX_PAGES = 5
DEPOT_TAB_PRESENT_RATIO = 0.08   # 页签存在：橙色占比实测 ~0.18，不存在 ~0
DEPOT_TAB_SELECTED_RATIO = 0.55  # 选中高亮：橙色占比实测 ~0.74，其他页签最高 ~0.52（残留高亮）

# 普通仓库每页 7x7 格网格（参考坐标：首格左上 46,673，格宽 80）
DEPOT_GRID_X0 = 46
DEPOT_GRID_Y0 = 673
DEPOT_CELL_SIZE = 80
DEPOT_GRID_COLS = 7
DEPOT_GRID_ROWS = 7
DEPOT_CELL_PAD = 6
DEPOT_CELL_FILL_MIN = 0.08

MENU_CUBE_BTN = (1019, 1281)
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


def layout_offset(rgb):
    """实测当前帧的布局偏移 (ox, oy)（物理像素，相对按比例换算的结果）。

    正常缩放 / DPI 下返回 (0, 0)。游戏把世界 UI 层整体平移时返回那个平移量，
    所有参考坐标（ROI、点击点）都要加上它。测量不可信（条带被遮 / 尺寸对不上）
    时回退 (0, 0)，行为和纯比例换算一致。rgb 通道顺序无关（只看亮度）。
    """
    if rgb is None:
        return 0, 0
    if _offset_cache[0] is rgb:
        return _offset_cache[1], _offset_cache[2]
    ox, oy = 0, 0
    try:
        shape = rgb.shape
        sx, sy = scale_factors(shape)
        h = shape[0]
        y0 = max(0, int(round(STRIP_BAND[0] * sy)))
        y1 = min(h, int(round(STRIP_BAND[1] * sy)))
        band = rgb[y0:y1]
        if band.shape[0] >= 4 and band.shape[1] >= 2:
            if band.ndim == 3:
                nonblack = band.max(axis=2) > 30
            else:
                nonblack = band > 30
            cols = nonblack.mean(axis=0)
            xs = np.flatnonzero(cols >= STRIP_COL_MIN)
            if xs.size >= 2:
                left, right = int(xs[0]), int(xs[-1])
                width = right - left + 1
                expect = STRIP_WIDTH_REF * sx
                if 0.85 * expect <= width <= 1.15 * expect:
                    dx = left - STRIP_LEFT_REF * sx
                    if abs(dx) > LAYOUT_OFFSET_TOL:
                        ox = int(round(dx))
    except Exception:
        ox, oy = 0, 0
    _offset_cache[0] = rgb
    _offset_cache[1] = ox
    _offset_cache[2] = oy
    return ox, oy


def frame_box(rgb, box):
    """参考坐标框 -> 当前帧像素框（含缩放与布局偏移），裁剪到帧内。"""
    x0, y0, x1, y1 = scale_box(rgb.shape, box)
    ox, oy = layout_offset(rgb)
    w, h = rgb.shape[1], rgb.shape[0]
    return (
        max(0, x0 + ox),
        max(0, y0 + oy),
        min(w, x1 + ox),
        min(h, y1 + oy),
    )


def frame_point(rgb_or_shape, x, y):
    """参考坐标点 -> 当前帧像素点（含缩放与布局偏移，不裁剪）。"""
    shape = rgb_or_shape.shape if hasattr(rgb_or_shape, "shape") else rgb_or_shape
    if hasattr(rgb_or_shape, "shape"):
        ox, oy = layout_offset(rgb_or_shape)
    else:
        ox, oy = 0, 0
    px, py = scale_point(shape, x, y)
    return px + ox, py + oy


def block_features(reg, mask):
    """在亮像素 mask 内统计棕/蓝/白像素数。reg 为 int16 RGB。"""
    r = reg[:, :, 0][mask].astype(np.int16)
    g = reg[:, :, 1][mask].astype(np.int16)
    b = reg[:, :, 2][mask].astype(np.int16)
    brown = int(((r > 70) & ((r - b) > 35) & (g < r)).sum())
    blue = int(((b - r > 30) & (b > 120)).sum())
    white = int((np.minimum(np.minimum(r, g), b) > 170).sum())
    return white, brown, blue


def scan_full(rgb, find_full, shape):
    """在宝箱 ROI 内找 FULL 特征。

    find_full(rgb, roi_box) 由调用方注入（任务层走 ok-script 的 FeatureSet /
    find_feature，特征 `inven_full` 由 ok_templates 标注导出到 assets/templates），
    返回 (x, y, w, h, score) 或 None。
    返回 (is_full, info)；info['kind'] 为 brown_full / blue_full。"""
    if find_full is None:
        return False, None
    x0, y0, x1, y1 = frame_box(rgb, ROI)
    hit = find_full(rgb, (x0, y0, x1, y1))
    if not hit:
        return False, None
    bx, by, tw, th, score = hit
    bx, by, tw, th = int(bx), int(by), int(tw), int(th)
    if tw <= 0 or th <= 0:
        return False, None
    reg = rgb[by:by + th, bx:bx + tw].astype(np.int16)
    if reg.size == 0:
        return False, None
    R, G, B = reg[:, :, 0], reg[:, :, 1], reg[:, :, 2]
    blue = int(((B - R > 30) & (B > 120)).sum())
    info = {
        "x": bx, "y": by, "w": tw, "h": th, "score": round(float(score), 3),
        "blue_ratio": round(blue / float(th * tw), 3),
    }
    if info["blue_ratio"] >= FULL_BLUE_RATIO:
        info["kind"] = "blue_full"
        return True, info
    info["kind"] = "brown_full"
    return True, info


def scan_chest_card(rgb):
    """在宝箱 ROI 内按白色卡片定位宝箱。

    普通图（深色背景）和高级图（亮红背景）掉的宝箱都是白色圆角卡片，
    图标不同但卡片尺寸、形状一致。返回 (state, info) 或 None：
    - STATE_CHEST：卡片内有有效图标（kind=brown 为旧棕色箱，kind=card 为新样式）
    - STATE_IGNORE：卡片内蓝色像素占主导（保留旧逻辑的蓝箱忽略）
    """
    if rgb is None:
        return None
    shape = rgb.shape
    sx, sy = scale_factors(shape)
    ar = max(sx * sy, 1e-6)
    x0, y0, x1, y1 = frame_box(rgb, ROI)
    reg = rgb[y0:y1, x0:x1]
    if reg.size == 0:
        return None
    reg16 = reg.astype(np.int16)
    white_mask = (reg16.min(axis=2) > CARD_WHITE_MIN).astype(np.uint8)
    num, labels, stats, _ = cv2.connectedComponentsWithStats(white_mask, connectivity=8)
    w_min = max(1, int(round(CARD_W_MIN * sx)))
    h_min = max(1, int(round(CARD_H_MIN * sy)))
    w_max = max(1, int(round(CARD_W_MAX * sx)))
    h_max = max(1, int(round(CARD_H_MAX * sy)))
    area_min = max(1, int(round(CARD_AREA_MIN * ar)))
    icon_min = max(1, int(round(CARD_ICON_MIN * ar)))
    dark_min = max(1, int(round(CARD_DARK_MIN * ar)))
    brown_min = max(1, int(round(BROWN_MIN * ar)))
    blue_min = max(1, int(round(BLUE_MIN * ar)))
    cards = []
    blue_ignore = None
    for i in range(1, num):
        x, y, w, h, area = [int(v) for v in stats[i]]
        if area < area_min or w < w_min or h < h_min or w > w_max or h > h_max:
            continue
        fill = area / float(w * h)
        if fill < CARD_FILL_MIN or fill > CARD_FILL_MAX:
            continue
        aspect = w / float(h)
        if aspect < CARD_ASPECT_MIN or aspect > CARD_ASPECT_MAX:
            continue
        sub = reg16[y:y + h, x:x + w]
        comp = labels[y:y + h, x:x + w] == i
        non_comp = ~comp
        icon = int((non_comp & (sub.min(axis=2) <= CARD_WHITE_MIN)).sum())
        dark = int((non_comp & (sub.max(axis=2) <= 100)).sum())
        if icon < icon_min or dark < dark_min:
            continue
        bright = sub.max(axis=2) > BRIGHT_THR
        white, brown, blue = block_features(sub, bright)
        n = max(1, int(bright.sum()))
        white_ratio = white / float(n)
        brown_ratio = brown / float(n)
        info = {
            "x": x0 + x, "y": y0 + y, "w": w, "h": h,
            "area": area, "fill": round(fill, 3),
            "white": white, "brown": brown, "blue": blue,
            "white_ratio": round(white_ratio, 3),
            "brown_ratio": round(brown_ratio, 3),
            "icon": icon,
        }
        if blue >= blue_min:
            if blue_ignore is None:
                info["kind"] = "blue"
                blue_ignore = info
            continue
        if (white_ratio >= WHITE_RATIO_MIN and brown >= brown_min
                and brown_ratio <= BROWN_RATIO_MAX):
            info["kind"] = "brown"
        else:
            info["kind"] = "card"
        cards.append(info)
    if cards:
        info = dict(cards[0])
        info["cards"] = len(cards)
        return STATE_CHEST, info
    if blue_ignore is not None:
        return STATE_IGNORE, blue_ignore
    return None


def detect_chest(rgb, find_full=None):
    """返回 (state, info)。state: empty / chest / full / ignore。"""
    if rgb is None:
        return STATE_EMPTY, None
    shape = rgb.shape
    sx, sy = scale_factors(shape)
    ar = max(sx * sy, 1e-6)  # 像素计数阈值随面积缩放

    is_full, full_info = scan_full(rgb, find_full, shape)
    if is_full:
        if full_info.get("kind") == "brown_full":
            return STATE_FULL, full_info
        return STATE_IGNORE, full_info

    card = scan_chest_card(rgb)
    if card is not None:
        return card

    x0, y0, x1, y1 = frame_box(rgb, ROI)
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
    x0, y0, x1, y1 = frame_box(rgb, box)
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
    sx, _sy = scale_factors(rgb.shape)
    inset = max(1, int(round(4 * sx)))
    n = 0
    for y0, y1 in CUBE_GRID_ROWS:
        for x0, x1 in _CUBE_COLS:
            px0, py0 = frame_point(rgb, x0, y0)
            px1, py1 = frame_point(rgb, x1, y1)
            px0, py0 = max(0, px0), max(0, py0)
            reg = rgb[py0 + inset:py1 - inset, px0 + inset:px1 - inset]
            if reg.size == 0:
                continue
            if float((reg.max(axis=2) > 100).mean()) >= CUBE_CELL_FILL_MIN:
                n += 1
    return n


def cube_merge_ready(rgb):
    """合成按钮是否亮起（蓝色）可点。"""
    if rgb is None:
        return False
    x0, y0, x1, y1 = frame_box(rgb, CUBE_MERGE_ROI)
    reg = rgb[y0:y1, x0:x1]
    if reg.size == 0:
        return False
    mean = reg.reshape(-1, 3).mean(axis=0)
    return float(mean[2] - mean[0]) >= CUBE_MERGE_BR_MIN


def cube_merge_done(rgb):
    """合成已出结果：按钮变灰 且 九宫格从 9 件变少（正常剩 1 件）。"""
    return (not cube_merge_ready(rgb)) and cube_filled_cells(rgb) < 9


# ---------- 普通仓库（数字页签 + 7x7 格） ----------
def depot_tab_point(index):
    """普通仓库数字页签 index(1..5) 的参考中心坐标。"""
    return DEPOT_TAB_X0 + DEPOT_TAB_DX * (index - 1), DEPOT_TAB_Y


def _depot_tab_orange_ratio(rgb, index):
    """页签 index 区域内橙色像素占比。选中页签是亮橙底（高），未选是深棕框（低），无页签接近 0。"""
    if rgb is None:
        return 0.0
    cx = DEPOT_TAB_X0 + DEPOT_TAB_DX * (index - 1)
    x0, y0 = frame_point(rgb, cx - DEPOT_TAB_HALF_W, DEPOT_TAB_Y - DEPOT_TAB_HALF_H)
    x1, y1 = frame_point(rgb, cx + DEPOT_TAB_HALF_W, DEPOT_TAB_Y + DEPOT_TAB_HALF_H)
    x0, y0 = max(0, x0), max(0, y0)
    reg = rgb[y0:y1, x0:x1].astype(np.int16)
    if reg.size == 0:
        return 0.0
    r = reg[:, :, 0]
    b = reg[:, :, 2]
    orange = (r > 90) & (r > b + 40)
    return float(orange.mean())


def depot_normal_pages(rgb, max_pages=DEPOT_TAB_MAX_PAGES):
    """普通仓库可用的数字页签数量（1..max_pages 顺序数，遇到不存在的页签就停）。

    不买 DLC 的账号只有 1~2 页；买了 DLC 的实测 5 页。
    """
    n = 0
    for i in range(1, max_pages + 1):
        if _depot_tab_orange_ratio(rgb, i) < DEPOT_TAB_PRESENT_RATIO:
            break
        n += 1
    return n


def depot_selected_page(rgb, max_pages=DEPOT_TAB_MAX_PAGES):
    """当前选中的普通仓库数字页签（1..max_pages）；没选中数字页签（如停在材料仓库）返回 0。"""
    if rgb is None:
        return 0
    best_ratio, best_idx = 0.0, 0
    for i in range(1, max_pages + 1):
        ratio = _depot_tab_orange_ratio(rgb, i)
        if ratio > best_ratio:
            best_ratio, best_idx = ratio, i
    if best_ratio < DEPOT_TAB_SELECTED_RATIO:
        return 0
    return best_idx


def depot_tab_selected(rgb, index):
    """普通仓库当前是否选中了数字页签 index。"""
    return depot_selected_page(rgb) == index


def depot_material_selected(rgb):
    """仓库面板当前是否停在材料仓库（DLC）页：没有任何普通仓库数字页签被高亮选中。"""
    return depot_selected_page(rgb) == 0


def depot_page_filled_cells(rgb):
    """普通仓库当前页 7x7 格里已占用的格子数（0~49）。"""
    if rgb is None:
        return 0
    n = 0
    for j in range(DEPOT_GRID_ROWS):
        for i in range(DEPOT_GRID_COLS):
            x0 = DEPOT_GRID_X0 + i * DEPOT_CELL_SIZE + DEPOT_CELL_PAD
            y0 = DEPOT_GRID_Y0 + j * DEPOT_CELL_SIZE + DEPOT_CELL_PAD
            x1 = x0 + DEPOT_CELL_SIZE - 2 * DEPOT_CELL_PAD
            y1 = y0 + DEPOT_CELL_SIZE - 2 * DEPOT_CELL_PAD
            px0, py0 = frame_point(rgb, x0, y0)
            px1, py1 = frame_point(rgb, x1, y1)
            px0, py0 = max(0, px0), max(0, py0)
            reg = rgb[py0:py1, px0:px1]
            if reg.size == 0:
                continue
            if float((reg.max(axis=2) > 100).mean()) >= DEPOT_CELL_FILL_MIN:
                n += 1
    return n


def depot_page_cells():
    return DEPOT_GRID_COLS * DEPOT_GRID_ROWS

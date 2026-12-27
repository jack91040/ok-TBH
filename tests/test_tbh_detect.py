# -*- coding: utf-8 -*-
"""离线检测单测：用实拍截图验证 tbh_detect 的分辨与缩放。"""
import os
import sys
import unittest

import cv2
import numpy as np
from ok.feature.FeatureSet import FeatureSet

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.tasks import tbh_detect as td  # noqa: E402

IMG_DIR = os.path.join(os.path.dirname(__file__), "images")
FULL_SOURCE = os.path.join(ROOT, "ok_templates", "battle_inven_full.png")


def load_rgb(name):
    p = os.path.join(IMG_DIR, name)
    bgr = cv2.imread(p)
    assert bgr is not None, f"missing test image {p}"
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def make_find_full(feature_set):
    """与 BaseTBHTask._find_full 同逻辑：在宝箱 ROI 内按特征名匹配 inven_full。"""

    def find_full(rgb, roi_box):
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        h, w = bgr.shape[:2]
        x0, y0, x1, y1 = roi_box
        boxes = feature_set.find_feature(
            bgr,
            td.FULL_FEATURE,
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

    return find_full


class TestChestDetect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        feature_set = FeatureSet(
            False,
            os.path.join(ROOT, "ok_templates", "coco_annotations.json"),
            0.002,
            0.002,
            default_threshold=0.8,
            template_folder=os.path.join(ROOT, "assets", "templates"),
        )
        cls.find_full = staticmethod(make_find_full(feature_set))
        cls.chest = load_rgb("chest_brown.png")
        cls.full_bgr = cv2.imread(FULL_SOURCE)

    def test_brown_chest(self):
        state, info = td.detect_chest(self.chest, self.find_full)
        self.assertEqual(state, td.STATE_CHEST)
        self.assertEqual(info["kind"], "brown")
        self.assertGreaterEqual(info["brown"], 800)

    def test_scaled_frame_detects_chest(self):
        small = cv2.resize(self.chest, (970, 892))
        state, info = td.detect_chest(small, self.find_full)
        self.assertEqual(state, td.STATE_CHEST)

    def test_inven_full(self):
        state, info = td.detect_chest(cv2.cvtColor(self.full_bgr, cv2.COLOR_BGR2RGB), self.find_full)
        self.assertEqual(state, td.STATE_FULL)
        self.assertEqual(info["kind"], "brown_full")
        self.assertEqual((info["x"], info["y"], info["w"], info["h"]), (956, 1444, 128, 92))

    def test_scaled_frame_detects_inven_full(self):
        small = cv2.cvtColor(cv2.resize(self.full_bgr, (970, 892)), cv2.COLOR_BGR2RGB)
        state, info = td.detect_chest(small, self.find_full)
        self.assertEqual(state, td.STATE_FULL)
        self.assertEqual(info["kind"], "brown_full")

    def test_blue_full_ignored(self):
        # 抹掉棕色 FULL，只留左侧蓝色框 FULL（828,1444）→ 判为 ignore
        img = self.full_bgr.copy()
        img[1444:1536, 956:1084] = 0
        state, info = td.detect_chest(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), self.find_full)
        self.assertEqual(state, td.STATE_IGNORE)
        self.assertEqual(info["kind"], "blue_full")

    def _high_map_frame(self):
        """把高等级地图的两张宝箱卡片贴到红底整屏帧的宝箱 ROI 里。"""
        cards = load_rgb("chest_high_cards.png")
        frame = np.zeros((td.REF_H, td.REF_W, 3), dtype=np.uint8)
        frame[:, :] = cards[0, 0]  # 取样红底
        x = (td.REF_W - cards.shape[1]) // 2
        y = td.ROI[1] + (td.ROI[3] - td.ROI[1] - cards.shape[0]) // 2
        frame[y:y + cards.shape[0], x:x + cards.shape[1]] = cards
        return frame

    def test_high_map_card_chests(self):
        state, info = td.detect_chest(self._high_map_frame(), self.find_full)
        self.assertEqual(state, td.STATE_CHEST)
        self.assertEqual(info["kind"], "card")
        self.assertEqual(info["cards"], 2)

    def test_scaled_high_map_card_chests(self):
        small = cv2.resize(self._high_map_frame(), (970, 892), interpolation=cv2.INTER_AREA)
        state, info = td.detect_chest(small, self.find_full)
        self.assertEqual(state, td.STATE_CHEST)
        self.assertEqual(info["cards"], 2)

    def test_red_background_alone_is_empty(self):
        frame = np.zeros((td.REF_H, td.REF_W, 3), dtype=np.uint8)
        frame[:, :] = (136, 22, 32)
        state, _info = td.detect_chest(frame, self.find_full)
        self.assertEqual(state, td.STATE_EMPTY)


class TestCubeDetect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.filled = load_rgb("cube_filled.png")
        cls.done = load_rgb("cube_done.png")
        cls.stop = load_rgb("cube_stop.png")

    def test_filled_grid_ready(self):
        self.assertEqual(td.cube_filled_cells(self.filled), 9)
        self.assertTrue(td.cube_merge_ready(self.filled))
        self.assertFalse(td.cube_merge_done(self.filled))

    def test_after_merge_done(self):
        self.assertEqual(td.cube_filled_cells(self.done), 1)
        self.assertFalse(td.cube_merge_ready(self.done))
        self.assertTrue(td.cube_merge_done(self.done))

    def test_stop_state_with_7_items(self):
        self.assertEqual(td.cube_filled_cells(self.stop), 7)
        self.assertFalse(td.cube_merge_ready(self.stop))

    def test_scaled_cube_detects(self):
        small = cv2.resize(self.filled, (970, 892))
        self.assertEqual(td.cube_filled_cells(small), 9)
        self.assertTrue(td.cube_merge_ready(small))

    def test_panels(self):
        self.assertTrue(td.cube_on(self.filled))
        self.assertTrue(td.menu_on(self.filled))


class TestDepotDetect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.material = load_rgb("depot_material.png")
        cls.p1 = load_rgb("depot_page1.png")
        cls.p2 = load_rgb("depot_page2.png")
        cls.p3 = load_rgb("depot_page3.png")

    def test_normal_pages(self):
        # 本号有 DLC，实测 5 个数字页签
        for img in (self.material, self.p1, self.p2, self.p3):
            self.assertEqual(td.depot_normal_pages(img), 5)

    def test_selected_page(self):
        self.assertEqual(td.depot_selected_page(self.material), 0)  # 停在材料仓库（DLC）
        self.assertEqual(td.depot_selected_page(self.p1), 1)
        self.assertEqual(td.depot_selected_page(self.p2), 2)
        self.assertEqual(td.depot_selected_page(self.p3), 3)
        self.assertTrue(td.depot_tab_selected(self.p2, 2))
        self.assertFalse(td.depot_tab_selected(self.p2, 3))
        self.assertTrue(td.depot_material_selected(self.material))
        self.assertFalse(td.depot_material_selected(self.p1))

    def test_filled_cells(self):
        self.assertEqual(td.depot_page_filled_cells(self.p1), 3)
        self.assertEqual(td.depot_page_filled_cells(self.p2), 0)
        self.assertEqual(td.depot_page_filled_cells(self.p3), 0)
        self.assertEqual(td.depot_page_cells(), 49)

    def test_tab_points(self):
        self.assertEqual(td.depot_tab_point(1), (145, 620))
        self.assertEqual(td.depot_tab_point(5), (433, 620))

    def test_scaled(self):
        small = cv2.resize(self.p1, (970, 892))
        self.assertEqual(td.depot_normal_pages(small), 5)
        self.assertEqual(td.depot_selected_page(small), 1)
        self.assertEqual(td.depot_page_filled_cells(small), 3)


if __name__ == "__main__":
    unittest.main()

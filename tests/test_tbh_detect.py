# -*- coding: utf-8 -*-
"""离线检测单测：用实拍截图验证 tbh_detect 的分辨与缩放。"""
import os
import sys
import unittest

import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.tasks import tbh_detect as td  # noqa: E402

IMG_DIR = os.path.join(os.path.dirname(__file__), "images")


def load_rgb(name):
    p = os.path.join(IMG_DIR, name)
    bgr = cv2.imread(p)
    assert bgr is not None, f"missing test image {p}"
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


class TestChestDetect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpl = cv2.imread(os.path.join(ROOT, "assets", "full2.png"))
        cls.chest = load_rgb("chest_brown.png")

    def test_brown_chest(self):
        state, info = td.detect_chest(self.chest, self.tmpl)
        self.assertEqual(state, td.STATE_CHEST)
        self.assertEqual(info["kind"], "brown")
        self.assertGreaterEqual(info["brown"], 800)

    def test_scaled_frame_detects_chest(self):
        small = cv2.resize(self.chest, (970, 892))
        state, info = td.detect_chest(small, self.tmpl)
        self.assertEqual(state, td.STATE_CHEST)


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


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import Mock
from vvd_quality_focus import reach_quality

class QualityFocusTest(unittest.TestCase):
    def test_inserted_slideshow_rows(self):
        focused=Mock(side_effect=["language","interval","repeat-on","fullscreen-hint-on","quality-preview","quality-thumbnail"])
        move=Mock()
        reach_quality("thumbnail",focused,move)
        self.assertEqual([c.args[0] for c in move.call_args_list],[108,108,108,108,106])
    def test_other_neighbor(self):
        focused=Mock(side_effect=["quality-thumbnail","quality-preview"]);move=Mock()
        reach_quality("preview",focused,move)
        move.assert_called_once_with(105)
    def test_already_focused(self):
        move=Mock();reach_quality("preview",lambda:"quality-preview",move)
        move.assert_not_called()
    def test_missing_row_or_stuck_focus(self):
        for state,count in (("reset-preferences",0),("repeat-on",8)):
            move=Mock()
            with self.assertRaises(AssertionError):
                reach_quality("thumbnail",lambda:state,move)
            self.assertEqual(move.call_count,count)
    def test_wrong_horizontal_neighbor(self):
        move=Mock()
        with self.assertRaises(AssertionError):
            reach_quality("thumbnail",lambda:"quality-preview",move)
        move.assert_called_once_with(106)
    def test_invalid_mode_no_input(self):
        move=Mock()
        with self.assertRaises(ValueError):reach_quality("original",lambda:None,move)
        move.assert_not_called()

if __name__=="__main__":unittest.main()

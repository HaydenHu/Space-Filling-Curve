"""Unit tests for the plugin language helper (no KiCad instance required)."""
from __future__ import annotations

import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'plugins'))

import space_filling_curve_i18n as i18n


class TestI18n(unittest.TestCase):
    def tearDown(self):
        i18n.set_language('en')

    def test_language_switch(self):
        i18n.set_language('en')
        self.assertEqual(i18n.t('label.order'), 'Order:')
        self.assertEqual(i18n.get_language(), 'en')

        i18n.set_language('zh-CN')
        self.assertEqual(i18n.get_language(), 'zh')
        self.assertEqual(i18n.t('label.order'), '阶数：')
        self.assertEqual(i18n.t('app.title'), '空间填充曲线')
        self.assertEqual(i18n.t('status.created', segments=12),
                         '已在 PCB 上创建 12 段。')
        self.assertEqual(
            i18n.t('status.created_in', segments=5, shape=i18n.t('shape.circle')),
            '已在选中的圆形内创建 5 段。')

    def test_fallbacks(self):
        self.assertEqual(i18n.set_language('fr'), 'en')
        self.assertEqual(i18n.get_language(), 'en')
        self.assertEqual(i18n.t('missing.key'), 'missing.key')
        self.assertEqual(i18n.set_language('zh_TW'), 'zh')
        self.assertEqual(i18n.t('label.shape'), '外形：')

    def test_all_languages_have_same_keys(self):
        en = set(i18n._STRINGS['en'])
        zh = set(i18n._STRINGS['zh'])
        self.assertEqual(en, zh)
        for key in en:
            self.assertTrue(i18n._STRINGS['en'][key].strip(), key)
            self.assertTrue(i18n._STRINGS['zh'][key].strip(), key)

    def test_detect_language_value(self):
        self.assertIn(i18n.detect_language(), i18n.LANGUAGES)

    def test_placeholders_present_in_both_languages(self):
        for key in ('status.created', 'status.created_in', 'status.group_skipped'):
            self.assertIn('{', i18n._STRINGS['en'][key], key)
            self.assertIn('{', i18n._STRINGS['zh'][key], key)


if __name__ == '__main__':
    unittest.main()

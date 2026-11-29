"""Russian is not a launcher language: a saved "ru" or a Russian Windows gets English."""
from pathlib import Path
import re
import sys
import unittest
from unittest import mock

PORT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PORT / 'launcher'))
import bbport_lang
import bbport_lang_more
import bbport_launcher_win as core

CYRILLIC = re.compile('[\u0400-\u04ff]')


class NoRussianTests(unittest.TestCase):
    def test_saved_russian_falls_back_to_english(self):
        settings = core.app_settings({'ui_language': 'ru', 'fps_mode': '60'})
        self.assertEqual(settings['ui_language'], 'en')
        self.assertEqual(settings['fps_mode'], '60')
        with mock.patch.object(core, 'LANG', settings['ui_language']):
            self.assertEqual(core._('Play'), 'Play')
            self.assertEqual(core._('Online co-op'), 'Online co-op')

    def test_other_saved_languages_are_kept(self):
        for language in ('', 'en', 'es', 'pt', 'ja'):
            with self.subTest(language=language):
                self.assertEqual(core.app_settings({'ui_language': language})['ui_language'], language)

    def test_russian_windows_gets_english(self):
        with mock.patch.object(core.ctypes, 'windll', create=True) as windll:
            windll.kernel32.GetUserDefaultUILanguage.return_value = 0x0419
            self.assertEqual(core.windows_language(), 'en')
            windll.kernel32.GetUserDefaultUILanguage.return_value = 0x040c
            self.assertEqual(core.windows_language(), 'fr')

    def test_russian_is_not_offered(self):
        self.assertNotIn('ru', dict(core.UI_LANGUAGES))
        self.assertNotIn('ru', bbport_lang.WINDOWS_LANGUAGES.values())
        self.assertNotIn('ru', bbport_lang_more.MORE)

    def test_other_languages_still_translate(self):
        with mock.patch.object(core, 'LANG', 'es'):
            self.assertEqual(core._('Play'), bbport_lang.TRANSLATIONS['es']['Play'])

    def test_choice_labels_are_english_strings(self):
        for options in (core.UI_LANGUAGES, core.LANGUAGES, core.UPSCALERS, core.DLSS_MODELS, core.FPS_MODES):
            for _value, label in options:
                self.assertIsInstance(label, str)
        for _key, title, _on in core.EFFECTS + core.ENHANCEMENTS:
            self.assertIsInstance(title, str)

    def test_no_russian_text_in_the_launcher(self):
        sources = [p for pattern in ('*.py', 'qml/*.qml', '*.sh', '*.in') for p in (PORT / 'launcher').glob(pattern)]
        found = [path.name for path in sources if CYRILLIC.search(path.read_text(encoding='utf-8'))]
        self.assertEqual(found, [])


if __name__ == '__main__':
    unittest.main()

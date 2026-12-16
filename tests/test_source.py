"""Import from a user-supplied folder or .zip - only usable voice archives of the chosen language are kept."""
import os
import tempfile
import unittest
import zipfile

from w101vr import source
from tests.test_build import make_wad


class P:
    def __init__(self, root, lang='de'):
        self.lang, self.data = lang, root
        self.voices = os.path.join(root, 'voices')
        os.makedirs(self.voices)

    def log(self, msg):
        pass


class ImportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        src = os.path.join(self.tmp.name, 'old-install', 'Data', 'GameData')
        os.makedirs(src)
        make_wad(os.path.join(src, 'Locale_de-Sound_Dialogue-WorldData.wad'), {'Sound/Dialogue/A_QST_01.mp3': b'x' * 99})
        make_wad(os.path.join(src, 'Locale_de-Root.wad'), {'Locale/de/GUI.lang': b'text'})          # text only
        make_wad(os.path.join(src, 'Locale_fr-Sound_Dialogue-WorldData.wad'), {'Sound/Dialogue/A_QST_01.mp3': b'y' * 9})
        self.src = os.path.join(self.tmp.name, 'old-install')

    def tearDown(self):
        self.tmp.cleanup()

    def test_folder(self):
        p = P(os.path.join(self.tmp.name, 'data'))
        source.import_source(p, self.src)
        self.assertEqual(os.listdir(p.voices), ['Locale_de-Sound_Dialogue-WorldData.wad'])

    def test_zip(self):
        z = os.path.join(self.tmp.name, 'backup.zip')
        with zipfile.ZipFile(z, 'w') as f:
            for root, _, files in os.walk(self.src):
                for n in files:
                    f.write(os.path.join(root, n), os.path.relpath(os.path.join(root, n), self.src))
        p = P(os.path.join(self.tmp.name, 'data'))
        source.import_source(p, z)
        self.assertEqual(os.listdir(p.voices), ['Locale_de-Sound_Dialogue-WorldData.wad'])

    def test_nothing_found(self):
        p = P(os.path.join(self.tmp.name, 'data'), lang='it')
        with self.assertRaises(SystemExit):
            source.import_source(p, self.src)


if __name__ == '__main__':
    unittest.main()

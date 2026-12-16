"""Launcher detection and patch verification - no game or launcher needed."""
import os
import tempfile
import time
import unittest

from w101vr.game import Game
from w101vr.voices import VoiceIndex
from tests.test_build import FakePaths, make_wad


def log_line(t, text):
    return time.strftime('%m/%d/%y %H:%M:%S', time.localtime(t)) + ' [STAT] ' + text + '\n'


class LauncherTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = FakePaths(self.tmp.name)
        make_wad(os.path.join(self.p.voices, 'Locale_de-Sound_Dialogue-WorldData.wad'),
                 {'Sound/Dialogue/Gamma_QST_01.mp3': b'DEUTSCH-gamma-' * 40})
        self.voices = VoiceIndex(self.p.voices)
        self.files = {'Sound/Dialogue/Gamma_QST_01.mp3': b'english-gamma' * 20, 'Textures/rock.dds': b'texture' * 50}
        self.p.launcher_log = os.path.join(self.tmp.name, 'WizardLauncher.Log.txt')
        self.game = Game(self.p, self.voices)

    def tearDown(self):
        self.tmp.cleanup()

    def write_log(self, *lines):
        with open(self.p.launcher_log, 'w', encoding='latin1') as f:
            f.writelines(log_line(time.time(), l) for l in lines)

    def test_package_done_is_not_launcher_done(self):
        # every package logs "Patch completed" - that must not count as the end of the launcher's run
        since = time.time() - 1
        self.write_log('CORE_PATCH_CLNT PatchClient.cpp      0343 PatchClient::Start',
                       'CORE_PATCH_SYS  Patcher.cpp          1381 Patch completed',
                       'CORE_PATCH_SYS  Patcher.cpp          1915 Patch completed.')
        self.assertFalse(self.game.launcher_finished(since))
        self.write_log('CORE_PATCH_CLNT PatchClient.cpp      1534 Game patched successful')
        self.assertTrue(self.game.launcher_finished(since))

    def test_old_log_does_not_count(self):
        self.write_log('CORE_PATCH_CLNT PatchClient.cpp      1534 Game patched successful')
        self.assertFalse(self.game.launcher_finished(time.time() + 5))

    def test_not_patched_checks_the_files(self):
        name = 'World-WorldData.wad'
        make_wad(os.path.join(self.p.game, name), self.files)
        self.assertEqual(self.game.not_patched([name]), [name])
        self.assertEqual(self.game._install(name, os.path.join(self.p.game, name)), 'ok')
        self.assertEqual(self.game.not_patched([name]), [])
        # the launcher puts its own file back -> must be detected, whatever was cached before
        make_wad(os.path.join(self.p.game, name), self.files)
        self.assertEqual(self.game.not_patched([name]), [name])


if __name__ == '__main__':
    unittest.main()

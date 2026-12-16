"""Tests with small synthetic WADs - no game files needed.  Run: python -m unittest discover tests"""
import os
import struct
import tempfile
import unittest

from w101vr import wad
from w101vr.build import Builder
from w101vr.voices import VoiceIndex


def make_wad(path, files, missing=()):
    """Write a KIWAD with the given {name: data}; entries in `missing` get zero bytes (not streamed yet)."""
    names = list(files)
    header_len = 13 + sum(21 + len(n) + 1 for n in names)
    head, body, off = bytearray(b'KIWAD' + struct.pack('<II', 1, len(names))), bytearray(), header_len
    for n in names:
        d = files[n]
        enc = n.encode() + b'\x00'
        head += struct.pack('<III', off, len(d), 0xFFFFFFFF) + b'\x00' + struct.pack('<II', wad.kcrc(d), len(enc)) + enc
        body += bytes(len(d)) if n in missing else d
        off += len(d)
    with open(path, 'wb') as f:
        f.write(head + body)


class FakePaths:
    def __init__(self, root):
        self.lang = 'de'
        self.game = os.path.join(root, 'game')
        self.voices = os.path.join(root, 'voices')
        self.backup = os.path.join(root, 'originals')
        self.built = os.path.join(root, 'built')
        for d in (self.game, self.voices, self.backup, self.built):
            os.makedirs(d)

    def log(self, msg):
        pass


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = FakePaths(self.tmp.name)
        make_wad(os.path.join(self.p.voices, 'Locale_de-Sound_Dialogue-WorldData.wad'), {
            'Sound/Dialogue/Gamma_QST_01.mp3': b'DEUTSCH-gamma-' * 40,
            'Sound/Dialogue/Ambrose_QST_01.mp3': b'DEUTSCH-ambrose' * 10,
        })
        self.voices = VoiceIndex(self.p.voices)
        self.files = {
            'Sound/Dialogue/Gamma_QST_01.mp3': b'english-gamma' * 20,
            'Sound/Dialogue/New_001_01.mp3': b'english-new-line' * 30,
            'Textures/rock.dds': b'texture' * 50,
        }

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, name, streamed):
        out = os.path.join(self.p.built, name)
        orig_entries, _ = wad.read_index(os.path.join(self.p.backup, name))
        built_entries, _ = wad.read_index(out)
        for o, b in zip(orig_entries, built_entries):
            self.assertEqual(o['name'], b['name'])
            if wad.norm(o['name']) == 'Sound/Dialogue/Gamma_QST_01.mp3':
                self.assertEqual(wad.read_entry(out, b), b'DEUTSCH-gamma-' * 40)
                self.assertEqual(wad.kcrc(wad.read_entry(out, b)), b['crc'])
            else:  # untouched entries keep offset, size and CRC
                self.assertEqual((o['off'], o['size'], o['crc']), (b['off'], b['size'], b['crc']))
        self.assertEqual(os.path.exists(out + '.utd'), streamed)
        return built_entries

    def test_complete_wad_gets_no_utd(self):
        make_wad(os.path.join(self.p.game, 'World-WorldData.wad'), self.files)
        Builder(self.p, self.voices).build('World-WorldData.wad')
        self.check('World-WorldData.wad', streamed=False)

    def test_streamed_wad_keeps_utd_consistent(self):
        name = 'Sound_Dialogue-WorldData.wad'
        make_wad(os.path.join(self.p.game, name), self.files, missing={'Sound/Dialogue/New_001_01.mp3'})
        entries, _ = wad.read_index(os.path.join(self.p.game, name))
        # the game already streamed Gamma (English) and the texture
        wad.write_utd(os.path.join(self.p.game, name + '.utd'),
                      [(0, e['off'], e['size'], e['crc']) for e in entries if not wad.norm(e['name']).startswith('Sound/Dialogue/New')])
        Builder(self.p, self.voices).build(name)
        built = self.check(name, streamed=True)
        recs = {r[1]: r for r in wad.read_utd(os.path.join(self.p.built, name + '.utd'))}
        gamma = next(e for e in built if wad.norm(e['name']) == 'Sound/Dialogue/Gamma_QST_01.mp3')
        new = next(e for e in built if wad.norm(e['name']) == 'Sound/Dialogue/New_001_01.mp3')
        self.assertIn(gamma['off'], recs)          # German recording marked as present
        self.assertNotIn(new['off'], recs)         # not-yet-streamed English line stays streamable
        self.assertEqual(len(recs), 2)             # old English Gamma record replaced, texture kept

    def test_incomplete_full_wad_is_not_captured(self):
        make_wad(os.path.join(self.p.game, 'Half-WorldData.wad'), self.files, missing={'Textures/rock.dds'})
        with self.assertRaises(OSError):
            Builder(self.p, self.voices).build('Half-WorldData.wad')

    def test_rebuild_recognises_own_build(self):
        name = 'World-WorldData.wad'
        make_wad(os.path.join(self.p.game, name), self.files)
        b = Builder(self.p, self.voices)
        b.build(name)
        # simulate: our build was installed into the game, then built again
        os.replace(os.path.join(self.p.built, name), os.path.join(self.p.game, name))
        self.assertFalse(b.capture_original(name))  # must not overwrite the saved original with our build

    def test_prefers_recording_of_matching_voice_archive(self):
        # the same name in two voice archives with different recordings: the archive that belongs to the
        # game archive wins, everywhere else the first one found
        make_wad(os.path.join(self.p.voices, 'Locale_de-Sound_Dialogue_GEN-WorldData.wad'), {
            'Sound/Dialogue/Gamma_QST_01.mp3': b'DEUTSCH-gamma-GEN' * 40,
        })
        voices = VoiceIndex(self.p.voices)
        gen = voices.recording('Sound/Dialogue/Gamma_QST_01.mp3', 'Sound_Dialogue_GEN-WorldData.wad')[0]
        other = voices.recording('Sound/Dialogue/Gamma_QST_01.mp3', 'World-WorldData.wad')[0]
        self.assertEqual(gen, b'DEUTSCH-gamma-GEN' * 40)
        self.assertEqual(other, b'DEUTSCH-gamma-' * 40)


if __name__ == '__main__':
    unittest.main()

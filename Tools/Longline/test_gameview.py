"""Packaging tests only. No Unity scene is driven by this suite."""
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from gameview import pack
from pair import validate_set, validate_recovery


class CaptureTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name)

    def log(self, times):
        with (self.path/'frames.csv').open('w', newline='') as stream:
            out = csv.writer(stream)
            out.writerow(['frame','seconds'])
            for frame, time in enumerate(times):
                out.writerow([frame,time])
                (self.path/f'{frame:05}.jpg').touch()

    @patch('gameview.encoder', return_value='ffmpeg')
    @patch('gameview.subprocess.run')
    def test_full_length(self, run, encoder):
        self.log(i/20 for i in range(3600))
        pack(self.path)
        run.assert_called_once()
        self.assertIn('03599.jpg', (self.path/'frames.ffconcat').read_text())

    def test_setting_evidence(self):
        rows = [dict(phase=phase, settled='True', released='12', pilot='2', driver='1',
                     lifted='True' if phase == 'Paying' else 'False', crossed='1')
                for phase in 'HeldA CastA FloatA LeadDown Paying TailDown HeldB CastB Complete'.split()]
        validate_set(rows)
        for i in range(len(rows)):
            with self.assertRaises(ValueError):
                validate_set(rows[:i]+rows[i+1:])
        for key, invalid in [('pilot', '0'), ('lifted', 'False'), ('settled', 'False'), ('released', '9')]:
            with self.assertRaises(ValueError):
                validate_set([dict(row, **{key: invalid}) for row in rows])

    def test_recovery_evidence(self):
        rows = [dict(phase=phase, settled=str(phase=='Complete'), released='12', pilot='2', driver='1',
                     lifted='True' if phase == 'Paying' else 'False', crossed='1')
                for phase in 'HeldA CastA FloatA LeadDown Paying TailDown HeldB CastB Complete'.split()]
        for phase, drive in [('Hooked','Brake'),('AtRail','Brake'),('Belayed','Brake'),
                             ('Threaded','Run'),('Threaded','Brake'),('Threaded','Run'),
                             ('AtRoller','Brake'),('Idle','Slow'),('Idle','Brake')]:
            rows.append(dict(recovery=phase, drive=drive, stage='Haul' if phase=='Idle' else 'Picked',
                             feed='0' if drive=='Brake' else '1', settled='False'))
        validate_recovery(rows)
        for index in range(9, len(rows)):
            with self.assertRaises(ValueError):
                validate_recovery(rows[:index]+rows[index+1:])

    def test_raw_capture(self):
        import io
        import os
        import zipfile
        from raw_capture import export
        self.log([0, .09, .16])
        output = self.path/'return'
        jpeg = os.urandom(940000)
        (self.path/'00001.jpg').write_bytes(jpeg)
        (self.path/'listener.wav').write_bytes(b'audio')
        export(self.path, output)
        parts = sorted(output.iterdir())
        self.assertEqual(len(parts), 2)
        with zipfile.ZipFile(io.BytesIO(b''.join(p.read_bytes() for p in parts))) as z:
            self.assertEqual(z.read('00001.jpg'), jpeg)
            self.assertEqual(z.read('listener.wav'), b'audio')
            self.assertEqual(z.read('frames.csv'), (self.path/'frames.csv').read_bytes())
        with self.assertRaises(FileExistsError):
            export(self.path, output)

    def test_bad_clocks(self):
        for times in [[0,181],[0,0],[0,float('nan')],[0,2,1]]:
            self.log(times)
            with self.assertRaisesRegex(ValueError,'clock'):
                pack(self.path)

    def test_missing_image(self):
        self.log([0,1])
        (self.path/'00001.jpg').unlink()
        with self.assertRaisesRegex(ValueError,'Missing'):
            pack(self.path)


if __name__ == '__main__':
    unittest.main()

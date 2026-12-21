"""Packaging tests only. No Unity scene is driven by this suite."""
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from gameview import pack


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

import tempfile
import unittest
from pathlib import Path

from local_files import atomic_binary_writer


class AtomicWriteTests(unittest.TestCase):
    def test_successful_write_replaces_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings"
            path.write_bytes(b"old")
            with atomic_binary_writer(path) as file:
                file.write(b"new")
                self.assertEqual(path.read_bytes(), b"old")
            self.assertEqual(path.read_bytes(), b"new")
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_failed_write_preserves_previous_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings"
            path.write_bytes(b"old")
            with self.assertRaises(RuntimeError):
                with atomic_binary_writer(path) as file:
                    file.write(b"incomplete")
                    raise RuntimeError("interrupted")
            self.assertEqual(path.read_bytes(), b"old")
            self.assertEqual(list(path.parent.iterdir()), [path])

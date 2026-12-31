# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""The real user seal directory is never used in these tests."""
from io import BytesIO
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from src.seal_store import SLOTS, SealStore


def sample(color):
    stream = BytesIO()
    Image.new("RGBA", (27, 18), color).save(stream, "PNG")
    return stream.getvalue()


class SealStoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.store = SealStore(self.base / "临时 印鉴库")

    def test_lazy_local_user_path_and_missing_slot(self):
        with patch.dict(os.environ, {"LOCALAPPDATA": str(self.base)}):
            store = SealStore()
        self.assertEqual(store.root, self.base / "Yinjian" / "seals")
        self.assertEqual(list(SLOTS.values()), ["公章", "法人章", "财务章"])
        for slot in SLOTS:
            self.assertFalse(store.exists(slot))
            with self.assertRaises(FileNotFoundError):
                store.load(slot)
            store.delete(slot)
        with self.assertRaises(ValueError):
            store.save("../outside", b"data", False)
        with self.assertRaises(ValueError):
            store.save("legal", b"", True)
        self.assertFalse(store.root.exists())

    def test_protection_failure_does_not_create_files(self):
        with patch("src.seal_store._dpapi", side_effect=OSError("DPAPI")):
            with self.assertRaisesRegex(OSError, "未保存"):
                self.store.save("legal", sample("red"), True)
        self.assertFalse(self.store.root.exists())

    @unittest.skipUnless(os.name == "nt", "Windows DPAPI")
    def test_reopen_replace_and_delete_independently(self):
        entries = {"company": (sample("red"), True), "legal": (sample("blue"), False),
                   "finance": (sample("green"), True)}
        for slot, value in entries.items():
            self.store.save(slot, *value)
        reopened = SealStore(self.store.root)
        files = list(reopened.root.iterdir())
        self.assertEqual(len(files), 3)
        for path in files:
            self.assertNotIn(b"\x89PNG\r\n\x1a\n", path.read_bytes())
        for slot, value in entries.items():
            self.assertEqual(reopened.load(slot), value)
        replacement = sample("purple")
        reopened.save("legal", replacement, True)
        reopened.delete("finance")
        self.assertEqual(self.store.load("company"), entries["company"])
        self.assertEqual(self.store.load("legal"), (replacement, True))
        self.assertFalse(self.store.exists("finance"))
        self.assertEqual(len(list(reopened.root.iterdir())), 2)

    @unittest.skipUnless(os.name == "nt", "Windows DPAPI")
    def test_damaged_and_swapped_slots_never_return_a_different_seal(self):
        self.store.save("company", sample("red"), True)
        file = next(self.store.root.iterdir())
        original = file.read_bytes()
        self.store.save("legal", sample("blue"), False)
        for bad in (b"", b"not encrypted", original[:16],
                    (self.store.root / "legal.dpapi").read_bytes()):
            file.write_bytes(bad)
            with self.assertRaisesRegex(OSError, "公章"):
                self.store.load("company")
            self.assertEqual(file.read_bytes(), bad)
        self.assertEqual(self.store.load("legal"), (sample("blue"), False))

    @unittest.skipUnless(os.name == "nt", "Windows DPAPI")
    def test_failed_atomic_replacement_retains_old_ciphertext(self):
        self.store.save("finance", sample("black"), True)
        file = next(self.store.root.iterdir())
        original = file.read_bytes()

        def locked(temp, dest):
            self.assertEqual(dest, file)
            self.assertEqual(temp.parent, file.parent)
            self.assertNotIn(sample("gold"), temp.read_bytes())
            raise PermissionError("locked")

        with patch("src.seal_store.os.replace", side_effect=locked):
            with self.assertRaisesRegex(OSError, "目录权限"):
                self.store.save("finance", sample("gold"), False)
        self.assertEqual(list(self.store.root.iterdir()), [file])
        self.assertEqual(file.read_bytes(), original)
        self.assertEqual(self.store.load("finance"), (sample("black"), True))
        with patch.object(Path, "unlink", side_effect=PermissionError("locked")):
            with self.assertRaisesRegex(OSError, "权限"):
                self.store.delete("finance")
        self.assertEqual(file.read_bytes(), original)

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from docfaith.inference import run
from scripts.isolation import audit, fingerprint, inspect_reference


class Isolation(unittest.TestCase):
    def test_missing_is_not_clear(self):
        self.assertEqual(inspect_reference({}, None)[0]["state"], "MISSING")

    def test_exact_after_reencoding(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            im = Image.new("RGB", (47, 39), "green")
            im.save(p / "source.png")
            digest, dh = fingerprint(p / "source.png")
            (p / "source.png").unlink()
            im.save(p / "copy.bmp")
            _, exact, near = inspect_reference({digest: dh, "other": dh ^ 1}, p)
            self.assertEqual(exact, {digest})
            self.assertEqual(near, {"other"})

    def test_family_holds_group(self):
        fake = ({"a": 0, "b": 2}, {"a":"g","b":"g"}, {"a":{"DocVQA"}}, [("a","g"),("b","g")])
        with patch("scripts.isolation.local_index", return_value=fake):
            result = audit(None, {})
            self.assertEqual(result["flagged_images"], 2)
            self.assertEqual(result["cleared_for_transfer_or_confirmation"], 0)

    def test_no_candidate_inference(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / "manifest_candidates.jsonl").touch()
            with self.assertRaisesRegex(ValueError, "isolated"):
                run(p / "requests.jsonl", p / "out", None)
            self.assertFalse((p / "out").exists())

    def test_real_blocked_before_adapter_import(self):
        from docfaith.__main__ import main
        from docfaith.demo import write
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            req, out = p / "requests.jsonl", p / "out"
            write(req, [{"id": "one"}])
            write(p / "manifest.jsonl", [{"id":"one", "origin":"real", "pii_status":"no_pii_verified"}])
            adapter = Mock()
            with self.assertRaisesRegex(ValueError, "isolated"):
                run(req, out, adapter)
            adapter.assert_not_called()
            with patch("sys.argv", ["docfaith", "infer", str(req), str(out), "--adapter", "x:f"]), patch("docfaith.__main__.import_module") as loader:
                with self.assertRaisesRegex(ValueError, "isolated"):
                    main()
                loader.assert_not_called()
            self.assertFalse(out.exists())

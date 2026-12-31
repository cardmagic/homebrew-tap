"""Offline deterministic checks of the formula update and dispatch agreement."""
from pathlib import Path
import hashlib
import json
import subprocess
import unittest
from unittest.mock import patch

from update_lucash import TARGETS, release_pins, render_formula, verify_manifest

FORMULA = (Path(__file__).resolve().parents[1] / "Formula/lucash.rb").read_text()


class UpdateTest(unittest.TestCase):
    def setUp(self):
        import re
        from update_lucash import FORMULA_PIN
        self.matches = list(FORMULA_PIN.finditer(FORMULA))
        self.old = self.matches[0]["tag"]
        self.old_pins = {item["target"]: item["digest"] for item in self.matches}
        major, minor, patch = map(int, self.old[1:].split("."))
        self.new = f"v{major}.{minor}.{patch + 1}"
        self.pins = {target: str(index) * 64 for index, target in enumerate(TARGETS)}

    def test_exact_eight_lines_changed_and_idempotent(self):
        updated = render_formula(FORMULA, self.new, self.pins)
        self.assertEqual(len(FORMULA.splitlines()), len(updated.splitlines()))
        self.assertEqual(8, sum(a != b for a, b in zip(FORMULA.splitlines(), updated.splitlines())))
        self.assertEqual(updated, render_formula(updated, self.new, self.pins))

    def test_downgrade_and_same_tag_replacement_rejected(self):
        for tag in ("v0.0.0", self.old):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                render_formula(FORMULA, tag, self.pins)
        self.assertEqual(FORMULA, render_formula(FORMULA, self.old, self.old_pins))

    def test_missing_pin_and_ambiguous_formula_fail_closed(self):
        with self.assertRaises(ValueError):
            render_formula(FORMULA, self.new, {})
        with self.assertRaises(ValueError):
            render_formula(FORMULA + "\n" + self.matches[0].group(), self.new, self.pins)
        with self.assertRaises(ValueError):
            render_formula(FORMULA, self.new + "-rc.1", self.pins)

    def test_manifest_match_and_mismatch(self):
        manifest = {"tag": self.new, "source_sha": "a" * 40, "sha256": self.pins}
        verify_manifest(manifest, self.new, "a" * 40, self.pins)
        for changes in ({"tag": self.old}, {"source_sha": "b" * 40}, {"sha256": {}}, {"extra": "x"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                verify_manifest({**manifest, **changes}, self.new, "a" * 40, self.pins)

class ReleaseVerificationTest(unittest.TestCase):
    def fake_release(self, fail=None):
        tag = "v1.2.3"
        source = "a" * 40
        files = {}
        for target in TARGETS:
            archive = f"lucash-{target}.tar.gz"
            content = target.encode()
            files[archive] = content
            files[f"lucash-{target}.sha256"] = (
                hashlib.sha256(content).hexdigest() + "  " + archive + "\n"
            ).encode()
            files[f"lucash-{target}.sigstore.json"] = b"test bundle only"
        if fail == "sidecar":
            files[f"lucash-{TARGETS[0]}.sha256"] = b"wrong sidecar"
        assets = [
            {"name": name, "digest": f"sha256:{hashlib.sha256(content).hexdigest()}"}
            for name, content in files.items()
        ]
        if fail == "missing":
            assets.pop(0)
        if fail == "digest":
            assets[0]["digest"] = "sha256:" + "b" * 64
        attested = []

        def fake_gh(*args):
            if args[:2] == ("release", "view"):
                return json.dumps({
                    "tagName": tag, "isDraft": False, "isPrerelease": False, "assets": assets,
                })
            if args[0] == "api":
                return source
            if args[:2] == ("release", "download"):
                name = args[args.index("--pattern") + 1]
                path = Path(args[args.index("--dir") + 1])
                (path / name).write_bytes(files[name])
                return ""
            if args[:2] == ("attestation", "verify"):
                self.assertEqual(source, args[args.index("--source-digest") + 1])
                self.assertEqual(f"refs/tags/{tag}", args[args.index("--source-ref") + 1])
                self.assertTrue(Path(args[args.index("--bundle") + 1]).is_file())
                self.assertIn("--deny-self-hosted-runners", args)
                if fail == "attestation":
                    raise subprocess.CalledProcessError(1, args)
                attested.append(Path(args[2]).name)
                return ""
            self.fail(f"Unexpected gh operation: {args}")

        return tag, source, attested, fake_gh

    def test_all_four_assets_are_attested(self):
        tag, source, attested, fake = self.fake_release()
        with patch("update_lucash.gh", side_effect=fake):
            actual_source, pins = release_pins(tag)
        self.assertEqual(source, actual_source)
        self.assertEqual({target: hashlib.sha256(target.encode()).hexdigest() for target in TARGETS}, pins)
        self.assertEqual([f"lucash-{target}.tar.gz" for target in TARGETS], attested)

    def test_missing_digest_checksum_and_attestation_failure_stop_update(self):
        for failure in ("missing", "digest", "sidecar", "attestation"):
            tag, _, attested, fake = self.fake_release(failure)
            with self.subTest(failure=failure), patch("update_lucash.gh", side_effect=fake):
                with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                    release_pins(tag)
                self.assertEqual([], attested)


if __name__ == "__main__":
    unittest.main()

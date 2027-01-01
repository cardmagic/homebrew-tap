"""Exercise the actual publisher stages against an in-memory GitHub API."""
import base64
import inspect
import os
import re
import tempfile
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import publish_lucash as pub
from update_lucash import FORMULA_PIN, TARGETS, render_formula

BASE = "a" * 40
SHA = "b" * 40
ADVANCED = "c" * 40
BRANCH = "lucash-release-candidates/123-1"
OLD = (Path(__file__).resolve().parents[1] / pub.FORMULA).read_bytes()
OLD_TAG = FORMULA_PIN.search(OLD.decode())["tag"]
major, minor, patch_number = map(int, OLD_TAG[1:].split("."))
TAG = f"v{major}.{minor}.{patch_number + 1}"
NEW = render_formula(OLD.decode(), TAG, {target: str(i) * 64 for i, target in enumerate(TARGETS)}).encode()
DIGEST = pub.sha256(NEW)


class FakeGithub:
    def __init__(self):
        self.refs = {"main": BASE}
        self.formulas = {BASE: OLD, SHA: NEW}
        self.parent = BASE
        self.files = [{"filename": pub.FORMULA, "status": "modified"}]
        self.run = {
            "id": 1234, "head_sha": SHA, "head_branch": BRANCH, "event": "workflow_dispatch",
            "status": "completed", "conclusion": "success", "run_attempt": 1,
        }
        self.jobs = [{"name": name, "head_sha": SHA, "status": "completed", "conclusion": "success"}
                     for name in sorted(pub.REQUIRED)]
        self.calls = []
        self.dispatches = 0
        self.fail_patch = False
        self.run_count = 1
        self.run_reads = 0
        self.latest_run = None
        self.gate_response = {"context": pub.GATE, "state": "success"}

    def __call__(self, method, path, payload=None, **params):
        self.calls.append((method, path, payload, params))
        if (method, path) == ("GET", f"git/commits/{BASE}"):
            return {"tree": {"sha": "tree-base"}}
        if method == "GET" and path.startswith("git/ref/heads/"):
            return {"object": {"sha": self.refs[path.removeprefix("git/ref/heads/")]}}
        if (method, path) == ("GET", f"contents/{pub.FORMULA}"):
            return {"encoding": "base64", "content": base64.b64encode(self.formulas[params["ref"]]).decode()}
        if (method, path) == ("POST", "git/blobs"):
            assert base64.b64decode(payload["content"]) == NEW
            return {"sha": "blob"}
        if (method, path) == ("POST", "git/trees"):
            assert payload == {"base_tree": "tree-base", "tree": [
                {"path": pub.FORMULA, "mode": "100644", "type": "blob", "sha": "blob"}]}
            return {"sha": "tree"}
        if (method, path) == ("POST", "git/commits"):
            assert payload["parents"] == [BASE] and payload["tree"] == "tree"
            return {"sha": SHA}
        if (method, path) == ("GET", f"commits/{SHA}"):
            return {"sha": SHA, "parents": [{"sha": self.parent}], "files": self.files}
        if (method, path) == ("POST", "git/refs"):
            assert payload == {"ref": "refs/heads/" + BRANCH, "sha": SHA}
            self.refs[BRANCH] = SHA
            return {}
        if (method, path) == ("POST", f"actions/workflows/{pub.VALIDATION}/dispatches"):
            assert payload == {"ref": BRANCH, "inputs": {"candidate_sha": SHA}}
            self.dispatches += 1
            return None
        if (method, path) == ("GET", f"actions/workflows/{pub.VALIDATION}/runs"):
            assert params == {"branch": BRANCH, "event": "workflow_dispatch", "head_sha": SHA, "per_page": 100}
            self.run_reads += 1
            run = self.latest_run if self.run_reads > 1 and self.latest_run is not None else self.run
            return {"total_count": self.run_count, "workflow_runs": [run] * self.run_count}
        if (method, path) == ("GET", "actions/runs/1234/attempts/1/jobs"):
            return {"total_count": len(self.jobs), "jobs": self.jobs}
        if (method, path) == ("POST", f"statuses/{SHA}"):
            assert payload["context"] == pub.GATE and payload["state"] == "success"
            assert payload["target_url"] == f"https://github.com/{pub.REPO}/actions/runs/1234/attempts/1"
            assert self.run_reads >= 2
            return self.gate_response
        if (method, path) == ("PATCH", "git/refs/heads/main"):
            assert payload == {"sha": SHA, "force": False}
            if self.fail_patch:
                raise subprocess.CalledProcessError(1, ["gh", "api"], stderr="protected branch rejected")
            self.refs["main"] = SHA
            return {}
        raise AssertionError((method, path, payload, params))


class PublisherTest(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGithub()
        self.patcher = patch("publish_lucash.api", side_effect=self.gh)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def stage(self, content=NEW, tag=TAG, digest=DIGEST):
        return pub.stage(BASE, "main", digest, tag, BRANCH, content)

    def promote(self):
        pub.promote(BASE, "main", DIGEST, SHA, BRANCH)

    def staged(self):
        self.gh.refs[BRANCH] = SHA

    def assert_main_unchanged(self):
        self.assertEqual(self.gh.refs["main"], BASE)
        self.assertFalse(any(call[0] == "PATCH" for call in self.gh.calls))
        self.assertFalse(any(call[1].startswith("statuses/") for call in self.gh.calls))

    def publisher_env(self):
        return {
            "GITHUB_REPOSITORY": pub.REPO, "BRANCH": "main",
            "GITHUB_REF": "refs/heads/main", "BASE_SHA": BASE,
            "GITHUB_SHA": BASE, "FORMULA_SHA256": DIGEST, "TAG": TAG,
            "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "1",
        }

    def test_workflow_cli_entrypoint_stage_and_promote(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / "outputs"
            with patch.dict(os.environ, {**self.publisher_env(), "GITHUB_OUTPUT": str(output)}), \
                 patch("sys.argv", ["publish_lucash.py", "stage"]), \
                 patch("publish_lucash.Path.read_bytes", return_value=NEW):
                pub.main()
            self.assertEqual(output.read_text(), f"candidate_sha={SHA}\ncandidate_branch={BRANCH}\n")
            self.assert_main_unchanged()
            with patch.dict(os.environ, {**self.publisher_env(),
                            "CANDIDATE_SHA": SHA, "CANDIDATE_BRANCH": BRANCH}), \
                 patch("sys.argv", ["publish_lucash.py", "promote"]):
                pub.main()
            self.assertEqual(self.gh.refs["main"], SHA)

    def test_workflow_cli_ref_and_branch_guards(self):
        for env in ({"GITHUB_REF": "refs/heads/" + BRANCH},
                    {"GITHUB_SHA": ADVANCED},
                    {"BRANCH": "other"},
                    {"GITHUB_REPOSITORY": "other/repo"}):
            with self.subTest(env=env), patch.dict(os.environ, {**self.publisher_env(), **env}), \
                 patch("sys.argv", ["publish_lucash.py", "stage"]), self.assertRaises(ValueError):
                pub.main()
        self.assertEqual(self.gh.calls, [])

    def test_stage_commit_then_promote_exact_passed_candidate(self):
        self.assertEqual(self.stage(), SHA)
        self.assertEqual(self.gh.dispatches, 1)
        self.assert_main_unchanged()
        self.promote()
        self.assertEqual(self.gh.refs["main"], SHA)
        writes = [call[1] for call in self.gh.calls if call[0] in ("POST", "PATCH")]
        self.assertEqual(writes[-2:], [f"statuses/{SHA}", "git/refs/heads/main"])

    def test_idempotent_equal_formula_no_remote_mutations(self):
        self.assertIsNone(self.stage(OLD, OLD_TAG, pub.sha256(OLD)))
        self.assertTrue(all(call[0] == "GET" for call in self.gh.calls))

    def test_artifact_digest_rejected(self):
        with self.assertRaises(ValueError):
            self.stage(NEW + b"\n")
        self.assertEqual(self.gh.calls, [])

    def test_only_monotonic_formula_change_allowed(self):
        with self.assertRaises(ValueError):
            extra = NEW + b"\n"
            self.stage(extra, TAG, pub.sha256(extra))
        self.assertTrue(all(call[0] == "GET" for call in self.gh.calls))

    def test_no_downgrade_or_rewritten_pins(self):
        for tag in ("v0.0.0", OLD_TAG):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                self.stage(NEW, tag)
        self.assertTrue(all(call[0] == "GET" for call in self.gh.calls))

    def test_stale_main_never_stage(self):
        self.gh.refs["main"] = ADVANCED
        with self.assertRaisesRegex(ValueError, "Main advanced"):
            self.stage()
        self.assertTrue(all(call[0] == "GET" for call in self.gh.calls))

    def test_candidate_extra_files_rejected_before_dispatch(self):
        self.gh.files.append({"filename": "README.md", "status": "modified"})
        with self.assertRaisesRegex(ValueError, "changes more"):
            self.stage()
        self.assertEqual(self.gh.dispatches, 0)
        self.assert_main_unchanged()

    def test_candidate_wrong_parent_rejected(self):
        self.staged()
        self.gh.parent = ADVANCED
        with self.assertRaises(ValueError):
            self.promote()
        self.assert_main_unchanged()

    def test_candidate_ref_drift_rejected(self):
        self.gh.refs[BRANCH] = ADVANCED
        with self.assertRaises(ValueError):
            self.promote()
        self.assert_main_unchanged()

    def test_validation_failure_cancel_timeout_or_neutral_blocks(self):
        self.staged()
        for conclusion in ("failure", "cancelled", "timed_out", "neutral", "skipped"):
            with self.subTest(conclusion=conclusion), self.assertRaises(ValueError):
                self.gh.run["conclusion"] = conclusion
                self.promote()
        self.assert_main_unchanged()

    def test_wrong_run_commit_never_promote(self):
        self.staged()
        self.gh.run["head_sha"] = ADVANCED
        with self.assertRaises(ValueError):
            self.promote()
        self.assert_main_unchanged()

    def test_multiple_matching_runs_ambiguous(self):
        self.staged()
        self.gh.run_count = 2
        with self.assertRaises(ValueError):
            self.promote()
        self.assert_main_unchanged()

    def test_skipped_job_missing_job_duplicate_job_wrong_sha_fail_closed(self):
        self.staged()
        original = [job.copy() for job in self.gh.jobs]
        for jobs in (
            original[:-1],
            original[:-1] + [original[0].copy()],
            [{**original[0], "head_sha": ADVANCED}, *original[1:]],
            [{**original[0], "conclusion": "skipped"}, *original[1:]],
            [{**original[0], "status": "in_progress"}, *original[1:]],
        ):
            with self.subTest(jobs=jobs), self.assertRaises(ValueError):
                self.gh.jobs = jobs
                self.promote()
        self.assert_main_unchanged()

    def test_timeout_is_bounded_and_no_main_mutation(self):
        self.staged()
        with patch("publish_lucash.time.monotonic", side_effect=[0, 100, 100]):
            with self.assertRaisesRegex(
                ValueError,
                r"Timed out after waiting 100s for candidate CI \(no validation run\); main unchanged",
            ):
                pub.wait_for_validation(SHA, BRANCH, timeout=1)
        self.assert_main_unchanged()

    def test_timeout_reports_waited_run(self):
        self.staged()
        self.gh.run["status"] = "in_progress"
        self.gh.run["conclusion"] = None
        clock = iter([0, 0, 20, 20])
        with patch("publish_lucash.time.monotonic", side_effect=lambda: next(clock)), \
             patch("publish_lucash.time.sleep"):
            with self.assertRaisesRegex(
                ValueError,
                rf"Timed out after waiting 20s for candidate CI "
                rf"\(https://github.com/{re.escape(pub.REPO)}/actions/runs/1234\); main unchanged",
            ):
                pub.wait_for_validation(SHA, BRANCH, timeout=15)
        self.assertGreaterEqual(self.gh.run_reads, 1)
        self.assert_main_unchanged()

    def test_failed_validation_stops_without_waiting(self):
        self.staged()
        self.gh.run["conclusion"] = "failure"
        with patch("publish_lucash.time.sleep") as slept:
            with self.assertRaisesRegex(ValueError, "did not complete successfully"):
                pub.wait_for_validation(SHA, BRANCH)
        slept.assert_not_called()
        self.assert_main_unchanged()

    def test_default_validation_wait_is_seventy_five_minutes(self):
        default = inspect.signature(pub.wait_for_validation).parameters["timeout"].default
        self.assertEqual(default, 75 * 60)
        self.assertEqual(pub.VALIDATION_WAIT_SECONDS, 75 * 60)

    def test_main_race_blocks_promotion(self):
        self.staged()
        self.gh.refs["main"] = ADVANCED
        with self.assertRaisesRegex(ValueError, "Main advanced"):
            self.promote()
        self.assertEqual(self.gh.refs["main"], ADVANCED)
        self.assertFalse(any(call[0] == "PATCH" or call[1].startswith("statuses/") for call in self.gh.calls))

    def test_validation_newer_attempt_never_posts_gate(self):
        self.staged()
        self.gh.latest_run = {**self.gh.run, "run_attempt": 2}
        with self.assertRaisesRegex(ValueError, "attempt changed"):
            self.promote()
        self.assert_main_unchanged()

    def test_validation_newer_run_never_posts_gate(self):
        self.staged()
        self.gh.latest_run = {**self.gh.run, "id": 1235}
        with self.assertRaisesRegex(ValueError, "attempt changed"):
            self.promote()
        self.assert_main_unchanged()

    def test_gate_recording_failure_never_promotes(self):
        self.staged()
        self.gh.gate_response = {"context": "other", "state": "success"}
        with self.assertRaisesRegex(ValueError, "Gate status"):
            self.promote()
        self.assertEqual(self.gh.refs["main"], BASE)
        self.assertFalse(any(call[0] == "PATCH" for call in self.gh.calls))

    def test_protection_rejection_never_bypasses(self):
        self.staged()
        self.gh.fail_patch = True
        with self.assertRaises(subprocess.CalledProcessError):
            self.promote()
        self.assertEqual(self.gh.refs["main"], BASE)
        self.assertEqual([call[2] for call in self.gh.calls if call[0] == "PATCH"],
                         [{"sha": SHA, "force": False}])

    def test_promote_retry_no_second_write(self):
        self.staged()
        self.gh.refs["main"] = SHA
        self.promote()
        self.assertFalse(any(call[0] == "PATCH" or call[1].startswith("statuses/") for call in self.gh.calls))


class WorkflowGateTest(unittest.TestCase):
    def test_pr_and_dispatch_aggregate_names_are_distinct(self):
        root = Path(__file__).resolve().parents[1] / ".github/workflows"
        validation = (root / "lucash-validation.yml").read_text()
        publisher = (root / "lucash-release.yml").read_text()
        self.assertIn("pull_request:", validation)
        self.assertIn("workflow_dispatch:", validation)
        self.assertIn("if: always()", validation)
        self.assertIn("github.event_name == 'workflow_dispatch' && 'homebrew-ci-dispatch-gate' || 'homebrew-ci-gate'", validation)
        self.assertIn('test "$VALIDATE" = success', validation)
        self.assertIn('test "$HOMEBREW" = success', validation)
        self.assertIn('matrix:\n        os: [macos-26, macos-26-intel]', validation)
        self.assertNotIn("continue-on-error", validation)
        self.assertIn("homebrew-ci-dispatch-gate", pub.REQUIRED)
        self.assertNotIn(pub.GATE, pub.REQUIRED)
        self.assertEqual(publisher.count("statuses: write"), 1)
        self.assertIn("statuses: write", publisher.split("  publish:\n", 1)[1])
        self.assertNotIn("statuses: write", validation)

    def test_release_timeouts_outlast_validation_wait_under_ninety_minutes(self):
        publisher = (Path(__file__).resolve().parents[1] / ".github/workflows/lucash-release.yml").read_text()
        timeouts = {
            job: int(re.search(r"timeout-minutes: (\d+)", publisher.split(f"  {job}:\n", 1)[1]).group(1))
            for job in ("prepare", "stage", "publish")
        }
        self.assertEqual(timeouts, {"prepare": 5, "stage": 4, "publish": 79})
        self.assertGreaterEqual(timeouts["publish"] * 60 - pub.VALIDATION_WAIT_SECONDS, 4 * 60)
        self.assertLess(sum(timeouts.values()), 90)


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Stage a verified formula, test the exact candidate ref, then promote without bypass."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from update_lucash import FORMULA_PIN, render_formula, version

REPO = "cardmagic/homebrew-tap"
VALIDATION = "lucash-validation.yml"
FORMULA = "Formula/lucash.rb"
REQUIRED = {"validate-pr", "test-pr-homebrew (macos-26)", "test-pr-homebrew (macos-26-intel)"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def api(method, path, payload=None, **params):
    args = ["gh", "api", "--method", method, f"repos/{REPO}/{path}"]
    for key, value in params.items():
        args.extend(["-f", f"{key}={value}"])
    if payload is not None:
        args.extend(["--input", "-"])
    result = subprocess.check_output(
        args, text=True, input=json.dumps(payload) if payload is not None else None,
    )
    return json.loads(result) if result.strip() else None


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def commit_sha(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{40}", value), "Invalid commit SHA")
    return value


def branch_head(branch):
    return commit_sha(api("GET", f"git/ref/heads/{branch}")["object"]["sha"])


def formula_at(sha):
    response = api("GET", f"contents/{FORMULA}", ref=commit_sha(sha))
    require(response["encoding"] == "base64", "Expected base64 formula")
    return base64.b64decode(response["content"])


def verify_candidate(sha, base, digest):
    commit = api("GET", f"commits/{sha}")
    require(commit["sha"] == sha, "Unexpected candidate SHA")
    require([parent["sha"] for parent in commit["parents"]] == [base], "Candidate parent changed")
    require([(f["filename"], f["status"]) for f in commit["files"]] == [(FORMULA, "modified")],
            "Candidate changes more than the intended formula")
    require(sha256(formula_at(sha)) == digest, "Candidate formula digest mismatch")


def stage(base, branch, digest, tag, candidate_branch, content):
    require(sha256(content) == digest, "Prepared artifact digest differs")
    require(branch_head(branch) == base, "Main advanced; retry from current main")
    old = formula_at(base)
    matches = list(FORMULA_PIN.finditer(content.decode("utf-8")))
    pins = {match["target"]: match["digest"] for match in matches}
    require(render_formula(old.decode("utf-8"), tag, pins).encode("utf-8") == content,
            "Candidate must be the exact monotonic update of the original formula")
    if old == content:
        print(f"{tag} already published; nothing to do")
        return None
    tree_base = api("GET", f"git/commits/{base}")["tree"]["sha"]
    blob = api("POST", "git/blobs", {
        "content": base64.b64encode(content).decode("ascii"), "encoding": "base64",
    })["sha"]
    tree = api("POST", "git/trees", {
        "base_tree": tree_base,
        "tree": [{"path": FORMULA, "mode": "100644", "type": "blob", "sha": blob}],
    })["sha"]
    sha = commit_sha(api("POST", "git/commits", {
        "message": f"chore: bump Lucash formula to {tag}", "tree": tree, "parents": [base],
    })["sha"])
    verify_candidate(sha, base, digest)
    api("POST", "git/refs", {"ref": f"refs/heads/{candidate_branch}", "sha": sha})
    require(branch_head(candidate_branch) == sha, "Candidate branch changed before dispatch")
    api("POST", f"actions/workflows/{VALIDATION}/dispatches", {
        "ref": candidate_branch, "inputs": {"candidate_sha": sha},
    })
    return sha


def wait_for_validation(sha, candidate_branch, timeout=25 * 60):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = api("GET", f"actions/workflows/{VALIDATION}/runs",
                       branch=candidate_branch, event="workflow_dispatch", head_sha=sha, per_page=100)
        require(response["total_count"] <= 1, "Ambiguous candidate validation runs")
        if response["total_count"] == 1:
            run, = response["workflow_runs"]
            require(run["head_sha"] == sha and run["head_branch"] == candidate_branch
                    and run["event"] == "workflow_dispatch", "Wrong validation run")
            if run["status"] == "completed":
                require(run["conclusion"] == "success", f"Validation failed: {run['conclusion']}")
                response = api("GET", f"actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs",
                               per_page=100)
                jobs = response["jobs"]
                require(response["total_count"] == len(REQUIRED) == len(jobs)
                        and {job["name"] for job in jobs} == REQUIRED
                        and all(job["head_sha"] == sha and job["status"] == "completed"
                                and job["conclusion"] == "success" for job in jobs),
                        "Exact candidate did not pass all required jobs")
                print(f"All three required jobs passed on {sha}: run {run['id']}")
                return
        time.sleep(15)
    raise ValueError("Timed out awaiting candidate CI; main unchanged")


def promote(base, branch, digest, sha, candidate_branch):
    verify_candidate(sha, base, digest)
    require(branch_head(candidate_branch) == sha, "Candidate branch changed")
    wait_for_validation(sha, candidate_branch)
    require(branch_head(candidate_branch) == sha, "Candidate branch changed after validation")
    if branch_head(branch) == sha:
        print(f"Candidate {sha} already promoted")
        return
    require(branch_head(branch) == base, "Main advanced during validation; retry from current main")
    # Non-force fast-forward only; required branch checks are enforced by GitHub.
    # A concurrent unrelated advancement cannot be overwritten.
    api("PATCH", f"git/refs/heads/{branch}", {"sha": sha, "force": False})
    require(branch_head(branch) == sha and sha256(formula_at(sha)) == digest,
            "Could not verify exact candidate on main")
    print(f"Published CI-tested candidate {sha}")


def main():
    require(os.environ["GITHUB_REPOSITORY"] == REPO, "Unexpected repository")
    branch = os.environ["BRANCH"]
    require(branch == "main" and os.environ["GITHUB_REF"] == "refs/heads/main", "Publisher runs only on main")
    base = commit_sha(os.environ["BASE_SHA"])
    require(base == os.environ["GITHUB_SHA"], "Publisher must start from exact prepared base")
    digest = os.environ["FORMULA_SHA256"]
    require(re.fullmatch(r"[a-f0-9]{64}", digest), "Invalid formula digest")
    tag = os.environ["TAG"]
    version(tag)
    candidate_branch = f"lucash-release-candidates/{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
    require(re.fullmatch(r"lucash-release-candidates/[0-9]+-[0-9]+", candidate_branch),
            "Invalid candidate branch")
    if sys.argv[1:] == ["stage"]:
        sha = stage(base, branch, digest, tag, candidate_branch, Path("candidate/lucash.rb").read_bytes())
        if sha:
            with open(os.environ["GITHUB_OUTPUT"], "a") as output:
                print(f"candidate_sha={sha}\ncandidate_branch={candidate_branch}", file=output)
    elif sys.argv[1:] == ["promote"]:
        require(candidate_branch == os.environ["CANDIDATE_BRANCH"], "Unexpected candidate branch")
        promote(base, branch, digest, commit_sha(os.environ["CANDIDATE_SHA"]), candidate_branch)
    else:
        raise ValueError("Expected stage or promote")


if __name__ == "__main__":
    main()

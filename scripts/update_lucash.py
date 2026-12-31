#!/usr/bin/env python3
"""Update only Lucash's four Homebrew archive URLs and SHA-256 pins."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

REPO = "lucash-org/lucash"
WORKFLOW = f"{REPO}/.github/workflows/lucash-release.yml"
TARGETS = (
    "aarch64-apple-darwin",
    "x86_64-apple-darwin",
    "aarch64-unknown-linux-gnu",
    "x86_64-unknown-linux-gnu",
)
TAG_PATTERN = r"v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
SHA256_PATTERN = r"[a-f0-9]{64}"
FORMULA_PIN = re.compile(
    rf'(?m)^(?P<indent> +)url "https://github\.com/{REPO}/releases/download/'
    rf'(?P<tag>{TAG_PATTERN})/lucash-(?P<target>[a-z0-9_-]+)\.tar\.gz"\n'
    rf'(?P=indent)sha256 "(?P<digest>{SHA256_PATTERN})"$'
)


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True)


def version(tag):
    if not re.fullmatch(TAG_PATTERN, tag):
        raise ValueError(f"Not a stable release tag: {tag!r}")
    return tuple(map(int, tag[1:].split(".")))


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def release_pins(tag):
    """Fail closed unless all four published archives match their checksums and provenance."""
    version(tag)
    release = json.loads(gh(
        "release", "view", tag, "--repo", REPO,
        "--json", "tagName,isDraft,isPrerelease,assets",
    ))
    if release["tagName"] != tag or release["isDraft"] or release["isPrerelease"]:
        raise ValueError(f"Expected published stable release {tag}")
    source_sha = gh("api", f"repos/{REPO}/commits/{tag}", "--jq", ".sha").strip()
    if not re.fullmatch(r"[a-f0-9]{40}", source_sha):
        raise ValueError("Missing exact source commit")
    assets = {}
    for entry in release["assets"]:
        if entry["name"] in assets:
            raise ValueError(f"Duplicate release asset: {entry['name']}")
        assets[entry["name"]] = entry.get("digest")
    pins = {}
    with tempfile.TemporaryDirectory(prefix="lucash-brew-assets-") as directory:
        directory = Path(directory)
        for target in TARGETS:
            archive_name = f"lucash-{target}.tar.gz"
            checksum_name = f"lucash-{target}.sha256"
            bundle_name = f"lucash-{target}.sigstore.json"
            for name in (archive_name, checksum_name, bundle_name):
                expected = assets.get(name)
                if not expected or not re.fullmatch(rf"sha256:{SHA256_PATTERN}", expected):
                    raise ValueError(f"Missing release asset digest: {name}")
                gh("release", "download", tag, "--repo", REPO,
                   "--pattern", name, "--dir", str(directory))
                if f"sha256:{digest(directory / name)}" != expected:
                    raise ValueError(f"Release metadata digest mismatch: {name}")
            checksum = (directory / checksum_name).read_text(encoding="ascii").split()
            actual = digest(directory / archive_name)
            if checksum != [actual, archive_name]:
                raise ValueError(f"Invalid checksum sidecar: {checksum_name}")
            gh("attestation", "verify", str(directory / archive_name),
               "--repo", REPO, "--bundle", str(directory / bundle_name),
               "--signer-workflow", WORKFLOW,
               "--source-ref", f"refs/tags/{tag}", "--source-digest", source_sha,
               "--deny-self-hosted-runners")
            pins[target] = actual
            print(f"Verified {target} {actual}")
    return source_sha, pins


def verify_manifest(manifest, tag, source_sha, pins):
    if manifest != {"tag": tag, "source_sha": source_sha, "sha256": pins}:
        raise ValueError("Dispatch manifest does not match verified release")


def render_formula(original, tag, pins):
    matches = list(FORMULA_PIN.finditer(original))
    if [match["target"] for match in matches] != list(TARGETS):
        raise ValueError("Unexpected formula platform layout; refusing to edit")
    if set(pins) != set(TARGETS) or not all(
        re.fullmatch(SHA256_PATTERN, value) for value in pins.values()
    ):
        raise ValueError("Exactly four valid SHA-256 pins are required")
    old_tags = {match["tag"] for match in matches}
    if len(old_tags) != 1:
        raise ValueError("Formula has inconsistent versions")
    old_tag = old_tags.pop()
    if version(tag) < version(old_tag):
        raise ValueError(f"Refusing downgrade from {old_tag} to {tag}")
    if old_tag == tag and any(match["digest"] != pins[match["target"]] for match in matches):
        raise ValueError(f"Refusing to rewrite immutable pins for {tag}")
    return FORMULA_PIN.sub(
        lambda match: (
            f'{match["indent"]}url "https://github.com/{REPO}/releases/download/'
            f'{tag}/lucash-{match["target"]}.tar.gz"\n'
            f'{match["indent"]}sha256 "{pins[match["target"]]}"'
        ),
        original,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    parser.add_argument(
        "--formula", type=Path,
        default=Path(__file__).resolve().parents[1] / "Formula/lucash.rb",
    )
    parser.add_argument("--manifest", type=Path, help="Independently verify the dispatch JSON payload")
    args = parser.parse_args()
    try:
        version(args.tag)
        if args.formula.name != "lucash.rb" or args.formula.is_symlink():
            raise ValueError("Expected a regular lucash.rb formula")
        original = args.formula.read_bytes().decode("utf-8")
        source_sha, pins = release_pins(args.tag)
        if args.manifest is not None:
            verify_manifest(json.loads(args.manifest.read_text()), args.tag, source_sha, pins)
        updated = render_formula(original, args.tag, pins)
        if original != updated:
            args.formula.write_bytes(updated.encode("utf-8"))
            print(f"Updated {args.formula} to {args.tag}")
        else:
            print(f"{args.formula} already matches {args.tag}")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Lucash formula update failed: {error}\n")


if __name__ == "__main__":
    main()

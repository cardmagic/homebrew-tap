# Homebrew Tap

Personal Homebrew tap for cardmagic packages.

## Installation

```bash
brew tap cardmagic/tap
```

## Packages

| Formula | Description | Install |
|---------|-------------|---------|
| [classifier](https://rubyclassifier.com) | Text classification with Bayesian, LSI, Logistic Regression, and kNN | `brew install cardmagic/tap/classifier` |
| [lucash](https://github.com/lucash-org/lucash) | Regular old bash shell with modern gradual typing, and its type checker `lsc` | `brew install cardmagic/tap/lucash` |
| [messages](https://github.com/cardmagic/messages) | Fuzzy search and browse Apple Messages/iMessage from CLI | `brew install cardmagic/tap/messages` |
| [notes](https://github.com/cardmagic/notes) | Fuzzy search, browse, create, and delete Apple Notes from CLI | `brew install cardmagic/tap/notes` |
| [reminders](https://github.com/cardmagic/reminders) | Fuzzy search and browse Apple Reminders from CLI | `brew install cardmagic/tap/reminders` |

## Requirements

- **messages**, **notes**, and **reminders** require Full Disk Access (System Settings > Privacy & Security > Full Disk Access)

## Lucash release automation

The Lucash release workflow invokes the tap's `lucash-release.yml` only after
publication of a stable release, passing a JSON `manifest` input with `tag`,
`source_sha`, and four target SHA-256 digests in `sha256`. Its dispatch token
needs Actions write access to this tap, not Contents write. The tap independently verifies the archive bytes, checksum sidecars,
release metadata, and GitHub build attestations against the exact tag and commit.
The candidate formula is tested with Homebrew on both Apple Silicon and Intel
macOS runners, then a separate write-scoped job updates only
`Formula/lucash.rb` if its original blob is unchanged. A repeated release with
the same pins is a no-op; an older release or differing pins for the same release
is refused. No tap credentials are needed by the verifier or tests.

For an isolated local bump, with authenticated GitHub CLI and Python 3.11+:

```bash
python3 -B -m unittest discover -s scripts -v
python3 -B scripts/update_lucash.py --tag v0.11.0
git diff -- Formula/lucash.rb
```

The updater does not push, install, or publish anything. Pull requests also run
the updater tests and install/test their exact pinned formula on both hosted
macOS architectures, with read-only permissions and no publishing jobs.

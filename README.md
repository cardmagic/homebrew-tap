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
The publisher stages an exact commit changing only `Formula/lucash.rb` on a
unique `lucash-release-candidates/` branch. It explicitly dispatches the
read-only validation workflow (the normal pull-request checks) on that commit,
with no new credentials. Once all three validation jobs and the dispatch aggregate gate pass on that exact SHA,
including Homebrew installation/tests on both Apple Silicon and Intel macOS,
a separate job posts the required `homebrew-ci-gate` commit status on that
exact candidate SHA, then fast-forwards main without force. The publisher waits
up to 75 minutes for that validation run so a long GitHub runner queue does not
fail a healthy release. A completed validation that did not succeed still stops
the publisher immediately. Only this publisher
job has `statuses: write`; the upstream dispatch token and validation jobs
cannot post the gate status. The shared validation workflow also requires success from all three validation
jobs through its always-run aggregate job. Main advancing, ambiguous CI,
failed, skipped, or missing checks, or a GitHub branch protection rejection
stops the publisher. A repeated release with the same pins is a no-op; an older
release or differing pins for the same release is refused. Candidate refs
remain available for audit. No tap credentials are needed by the verifier or
tests.

Configure main with the single required context `homebrew-ci-gate`, bound
to the verified GitHub Actions status/check source, with no bypass. A
disposable protected-branch test demonstrated that checks from
`workflow_dispatch` alone do not satisfy a required direct-push check. The
validation workflow deliberately names its dispatch aggregate
`homebrew-ci-dispatch-gate`, avoiding a collision with the explicit commit
status. Only pull-request runs emit a check named `homebrew-ci-gate`. Before enforcing the
rule on main, validate the actual status source app ID and protected-push
acceptance in an isolated branch. Do not require a pull request for this
exact-tested-commit fast-forward publisher. A GitHub rejection is fatal;
it never changes the protection settings.

For an isolated local bump, with authenticated GitHub CLI and Python 3.11+:

```bash
python3 -B -m unittest discover -s scripts -v
python3 -B scripts/update_lucash.py --tag v0.11.0
git diff -- Formula/lucash.rb
```

The updater does not push, install, or publish anything. Pull requests also run
the updater tests and install/test their exact pinned formula on both hosted
macOS architectures, with read-only permissions and no publishing jobs.

---
name: verify-release
description: Verify a zerv release across all distribution channels. Use after semantic-release cuts a version on main, after merging a PR that touches release workflows/assets, or when asked to check release health. Checks GitHub release assets, PyPI files, crates.io, npm packages and dist-tags, downloads and audits binaries, smoke-tests install.sh, pip wheel and npm installs in containers, and installs via cargo-binstall.
---

# Verify zerv release

Complete state every release must reach. Run each check; anything off = investigate before closing.

Before a release (a PR or a merge to `main`), use `verify-zerv` instead: it verifies a build of the checkout.

## Inputs

- `$VER` — released version, bare semver (e.g. `0.8.29`). Default: `gh release list --limit 1`. A `Draft` there still waits for its files: `deploy-github-release` publishes it after the upload.
- Tag = `v$VER`. PyPI package = `zerv-version`. crates.io crate = `zerv`. npm Main package = `zerv-version`, plus 8 Platform packages `@wisl/zerv-<os>-<cpu>[-musl]`. Repo = `wislertt/zerv`.
- For a prerelease (npm, PyPI and crates.io, from a `pre-release`-labelled PR on a `release/*`, `beta/*` or `develop` branch), `$VER` is the semver from that run's `zerv-versioning` job, e.g. `0.8.58-alpha.14571.post.41`; run sections 1 (npm, PyPI and crates.io parts), 4 and 6 only. The PyPI version is that run's pep440 output. crates.io's `max_stable_version` skips a prerelease: check `curl -s -A "zerv-verify" https://crates.io/api/v1/crates/zerv/$VER` returns the version instead. A prerelease has no GitHub release, so `cargo binstall` of it builds from source.

## 1. Channel presence

```bash
TAG="v$VER"
git fetch -q origin tag "$TAG" &&
  COMMIT="$(git rev-list -n 1 "$TAG")" &&
  gh run list --commit "$COMMIT" --json workflowName,conclusion   # cd + security green
gh release view "$TAG" -R wislertt/zerv --json isDraft,assets -q '"draft: \(.isDraft)", .assets[].name'
curl -s https://pypi.org/pypi/zerv-version/json | python3 -c "
import json,sys
d=json.load(sys.stdin)
print(d['info']['version'])
print('\n'.join(sorted(f['filename'] for f in d['releases']['$VER'])))"
curl -s -A "zerv-verify" https://crates.io/api/v1/crates/zerv | python3 -c "import json,sys; print(json.load(sys.stdin)['crate']['max_stable_version'])"
for p in zerv-version @wisl/zerv-{darwin-arm64,darwin-x64,linux-arm64,linux-arm64-musl,linux-x64,linux-x64-musl,win32-arm64,win32-x64}; do
  echo "$p $(npm view "$p@$VER" version --prefer-online 2>&1)"
done
npm view zerv-version dist-tags --prefer-online
npm view zerv-version time --json --prefer-online | grep "\"$VER\""
```

Expected:

- GH release: `draft: false` and **8 assets**, exactly `zerv-<triple>` for x86_64/aarch64 × unknown-linux-gnu/unknown-linux-musl/apple-darwin + `zerv-x86_64-pc-windows-msvc.exe` + `zerv-aarch64-pc-windows-msvc.exe`
- PyPI `$VER`: **9 files** — 8 wheels (manylinux_2_17 ×2 dual-tagged, musllinux_1_2 ×2, macosx ×2, win ×2) + 1 sdist
- crates.io `max_stable_version` = `$VER`
- crates.io needs the `-A` user agent or returns empty
- npm: all **9** packages print `$VER`. Dist-tags: a release has `latest` = `$VER`; a prerelease has `pre-release` = `$VER` and leaves `latest` alone
- npm: `zerv-version`'s publish time for `$VER` is later than every Platform package's (`npm view @wisl/zerv-<each> time --json`), so no install ever saw the Main package without its binaries
- npm caches 404s and stale metadata for minutes: always pass `--prefer-online`

## 2. Binary audit (linux assets)

```bash
rm -rf "/tmp/zerv_$VER" && mkdir "/tmp/zerv_$VER" && cd "/tmp/zerv_$VER"
gh release download "$TAG" -R wislertt/zerv -p 'zerv-*-unknown-linux-*'
for f in *; do
  echo "== $f"
  file "$f"
  grep -aoE 'GLIBC_[0-9.]+' "$f" | sort -uV | tail -1 || echo "static (no glibc refs)"
done
```

Expected:

- `*-gnu`: dynamically linked, stripped, max `GLIBC_2.17` — higher = compatibility regression (the whole point of the maturin `--zig` floor)
- `*-musl`: `statically linked`, stripped, **zero** GLIBC refs
- `.exe` assets: `PE32+ executable`, correct arch via `file`

## 3. install.sh smoke (containers)

Musl leg (alpine) — binary executing at all on musl is the proof; a gnu asset would fail exec:

```bash
docker run --rm alpine:3.20 sh -c '
  apk add -q curl git >/dev/null 2>&1 &&
  curl -fsSL https://raw.githubusercontent.com/wislertt/zerv/main/scripts/install.sh | sh &&
  git config --global user.email t@t && git config --global user.name t &&
  mkdir /r && cd /r && git init -q && git commit -q --allow-empty -m x && git tag v1.2.3 &&
  $HOME/.local/bin/zerv version'
```

Gnu leg (rockylinux 9, glibc 2.34 — the motivating case for the 2.17 floor):

```bash
docker run --rm rockylinux:9-minimal bash -c '
  microdnf install -y git tar gzip >/dev/null 2>&1;
  curl -fsSL https://raw.githubusercontent.com/wislertt/zerv/main/scripts/install.sh | sh &&
  git config --global user.email t@t && git config --global user.name t &&
  mkdir /r && cd /r && git init -q && git commit -q --allow-empty -m x && git tag v1.2.3 &&
  $HOME/.local/bin/zerv version'
```

Floor payoff leg (amazonlinux 2, glibc 2.26 — oldest glibc the 2.17 claim buys):

```bash
docker run --rm amazonlinux:2 bash -c '
  yum install -y -q git >/dev/null 2>&1;
  curl -fsSL https://raw.githubusercontent.com/wislertt/zerv/main/scripts/install.sh | sh &&
  git config --global user.email t@t && git config --global user.name t &&
  mkdir /r && cd /r && git init -q && git commit -q --allow-empty -m x && git tag v1.2.3 &&
  $HOME/.local/bin/zerv version'
```

Expected: all three print `1.2.3`.

Gotchas:

- `zerv version` needs a git repo — without one it exits with `VCS not found`; that still proves the binary runs, but tag the repo for the real check
- minimal images lack `file` → install.sh prints `file: command not found` on stderr and proceeds; cosmetic, not a failure
- alpine/rocky-minimal ship no `git` (and rocky needs `tar`+`gzip`) — install those first or every step after fails confusingly

## 4. pip install (PyPI wheels, containers)

Bookworm (gnu wheel — manylinux_2_17):

```bash
docker run -e VER="$VER" --rm python:3.14-slim-bookworm bash -c '
  apt-get update -qq >/dev/null && apt-get install -y -qq git >/dev/null &&
  pip install -q --no-cache-dir "zerv-version==$VER" &&
  git config --global user.email t@t && git config --global user.name t &&
  mkdir /r && cd /r && git init -q && git commit -q --allow-empty -m x && git tag v1.2.3 &&
  zerv version'
```

Alpine (musl wheel — musllinux_1_2):

```bash
docker run -e VER="$VER" --rm python:3.14-alpine sh -c '
  apk add -q git >/dev/null 2>&1 &&
  pip install -q --no-cache-dir "zerv-version==$VER" &&
  git config --global user.email t@t && git config --global user.name t &&
  mkdir /r && cd /r && git init -q && git commit -q --allow-empty -m x && git tag v1.2.3 &&
  zerv version'
```

Expected: both print `1.2.3`. Verify the wheel tag actually used matches the container libc (`pip download` or pip's install log) — gnu container must not silently fall back to sdist.

## 5. cargo-binstall

Resolution (local, fast):

```bash
cargo binstall --dry-run --no-confirm "zerv@$VER"
```

Expected: resolves, downloads the right asset for the host triple from github.com, `Dry-run: Not proceeding`. Pure defaults, no flags: `[package.metadata.binstall] pkg-fmt = "bin"` in rust/Cargo.toml + default pkg-url probing the versionless asset name do all the work.

Real install (container):

```bash
docker run -e VER="$VER" --rm rockylinux:9-minimal bash -c '
  microdnf install -y git tar gzip >/dev/null 2>&1;
  curl -LsSf https://github.com/cargo-bins/cargo-binstall/raw/main/install-from-binstall-release.sh | bash >/dev/null 2>&1 &&
  $HOME/.cargo/bin/cargo-binstall --no-confirm "zerv@$VER" &&
  git config --global user.email t@t && git config --global user.name t &&
  mkdir /r && cd /r && git init -q && git commit -q --allow-empty -m x && git tag v1.2.3 &&
  $HOME/.cargo/bin/zerv version'
```

Expected: `1.2.3`. The installer script ships the prebuilt cargo-binstall binary — no rust toolchain needed; invoke `cargo-binstall` directly, not `cargo binstall`.

Real install on the local machine (writes `~/.cargo/bin/zerv`) only on explicit request.

## 6. npm install (containers)

Four legs: glibc (`node:24-bookworm-slim`) and musl (`node:24-alpine`), each on x64 and arm64. `--platform` runs the other arch under emulation (Docker Desktop has it; a Linux host needs QEMU binfmt):

```bash
for plat in linux/amd64 linux/arm64; do for img in node:24-bookworm-slim node:24-alpine; do
  echo "== $img $plat"
  docker run --rm --platform "$plat" -e VER="$VER" "$img" sh -c '
    (apt-get update -qq && apt-get install -y -qq git) >/dev/null 2>&1 || apk add -q git >/dev/null 2>&1
    git config --global user.email t@t && git config --global user.name t &&
    mkdir /r && cd /r && git init -q && git commit -q --allow-empty -m x && git tag v1.2.3 &&
    mkdir /app && cd /app && npm init -y >/dev/null &&
    npm install --no-fund --no-audit --loglevel=error "zerv-version@$VER" >/dev/null &&
    echo "platform: $(ls node_modules/@wisl)" && cd /r &&
    echo "cli: $(/app/node_modules/.bin/zerv version)" &&
    echo "api: $(node -e "import(\"/app/node_modules/zerv-version/dist/index.js\").then(m => console.log(m.versionSync()))")"'
done; done
```

Expected per leg: exactly one Platform package, matching the container (`zerv-linux-x64`, `zerv-linux-x64-musl`, `zerv-linux-arm64`, `zerv-linux-arm64-musl`), and both `cli` and `api` print `1.2.3`.

Gotchas:

- install outside the git repo (`/app`), or the new `package.json` and `node_modules` make the tree dirty and the version grows `+master.0.g<hash>`
- `BinaryNotFound` = the Platform package was missing at install time (npm skips a missing optional dependency silently); check the publish order in section 1

## Report

End every run with a status report. One line per check: ✅ pass / ❌ fail, followed by the evidence (value found, expected). Every check NOT run due to a platform limit gets its own ⏭️ line with the reason — the report must state explicitly what was tested and what was skipped. Shape:

```markdown
# Release v0.8.29 verification

- ✅ cd run on merge commit — success
- ✅ GH release — 8/8 assets (gnu+musl ×2, mac ×2, win ×2)
- ✅ PyPI — 9/9 files
- ✅ crates.io — 0.8.29
- ✅ gnu binaries — max GLIBC_2.17 (x64, arm64), stripped
- ✅ musl binaries — static, zero glibc refs (x64, arm64), stripped
- ✅ install.sh alpine — musl asset runs, `1.2.3`
- ✅ install.sh rocky9 — gnu asset (glibc 2.34) runs, `1.2.3`
- ✅ install.sh amazonlinux:2 — gnu asset (glibc 2.26, floor payoff) runs, `1.2.3`
- ✅ pip bookworm — manylinux_2_17 wheel installs, `1.2.3`
- ✅ pip alpine — musllinux_1_2 wheel installs, `1.2.3`
- ✅ cargo-binstall dry-run — resolves zerv@0.8.29 with pure defaults
- ✅ cargo-binstall container — real install from GH asset, `1.2.3`
- ✅ npm — 9/9 packages at 0.8.29, `latest` = 0.8.29, Main package published after all 8 Platform packages
- ✅ npm install — glibc + musl × x64 + arm64, matching Platform package, cli + api `1.2.3`
- ⏭️ windows .exe binaries — not executed: no windows runner in docker; structure-only audit (PE32+ / arch via `file`) covered in section 2
- ⏭️ macOS darwin binaries — not executed: no macOS runner in docker; structure-only audit covered in section 2
- ⏭️ non-host-arch binaries — not executed: containers run host arch only (the npm legs in section 6 are the exception, they run both arches)
```

Any ❌ → investigation line under it with observed vs expected, then next action (rerun job, re-execute workflow, fix + new release). Do not fix silently inside the report — surface it.

## Pass criteria

All lines ✅ = release complete. Record the run in the ticket or debrief of the release and note anything that needed a job rerun.

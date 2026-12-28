# Import into Git

Choose one method. A ZIP is a source tree without Git metadata. The companion
bundle contains the full reconstructed commit graph and all release tags.

## Recommended: import the Git bundle

Download the bundle, then run from any desktop shell with Git installed:

```sh
git clone BPI-R4_Engineering.bundle bpi-r4-engineering
cd bpi-r4-engineering
git branch --show-current
git tag --list
git log --oneline --decorate --all
```

Create an empty remote repository with your Git provider (do not initialize it
with a README if you want to upload the existing history). Replace the URL
below with your repository's real URL.

```sh
git remote set-url origin https://github.com/YOUR-ACCOUNT/bpi-r4-engineering.git
git push -u origin main
git push origin --tags
```

No remote has been created or pushed by the repository packaging process.
Use your own account and authentication; do not put a token in the URL or in Git.

## Alternative: import the source ZIP

Extract the ZIP, enter the unpacked `BPI-R4-Engineering` directory and run:

```sh
git init -b main
git add .
git commit -m "Import BPI-R4 project snapshots"
git remote add origin https://github.com/YOUR-ACCOUNT/bpi-r4-engineering.git
git push -u origin main
```

This imports all visible release directories, but creates a single commit
rather than the separate tagged history. The bundle is preferred if history
matters. Do not import both as separate histories into the same empty remote.

## Work with one evolution

```sh
git tag --list
git show hardware/rev-c:hardware/rev-c/README.md
git switch --detach hardware/rev-c
# Return to the consolidated branch:
git switch main
```

For separate distribution, the folders named in the root release table are
self-contained snapshots. To export a single release, run for example:

```sh
sh scripts/export-release.sh hardware/rev-c
```

The result is a ZIP in `dist/`. The GitHub workflow runs only offline checks
and never deploys to or modifies a physical router.

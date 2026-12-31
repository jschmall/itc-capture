# itc-capture

A kit for volunteers: one container that records ITC (220 MHz railroad radio) packets to a file. `capture.py` runs the
fredd decoder from the fredhub repository; the decoder itself is changed there, not here.

- Readers are radio hobbyists, not developers: keep the README short, in plain words, with commands that work as written.
- The container has no network (`network_mode: none`). Keep it so: the README promises it.
- Do not use known radio ID prefixes or railroad names in `capture.py`: finding unknown ones is the purpose.
- Never commit a capture. Captures are private: they show roughly where a person lives.
- Nothing identifying in tracked files or commit metadata (host names, IPs, dongle serials, locations).
- Dongle serials must never be in the log or in the files: `test/test_capture.py` checks the log.
- Python standard library only. Test with the made-up capture (README, "For maintainers") before each release.
- The image has software with the GPL. Its source goes out with it, as the image `X.Y.Z-source` (Dockerfile, target `source`):
  never publish an image without it, and never delete it while the image can be downloaded. A new part that is not a Debian
  package needs its licence and its source there too, and a line in `LICENSES.md`.

## Changelog

`CHANGELOG.md` follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), in the same style as fredhub. It is for the
volunteers, who do not see the code. Write the entry under `## [Unreleased]` **in the same commit** as the change.

- **Entry:** what a volunteer sees or must do: modes, messages, settings and defaults, the content of the files, the compose file,
  needed disk space, a new fredd version, corrected errors, new help in the README.
- **No entry:** refactors, comments, tests, spelling, this file, merges and release commits. A correction of something that is not
  released yet: change its entry instead. Not sure? If a person who updates must know it or can see it, write an entry.
- **Groups**, only these, in this order, without empty ones: Added, Changed, Deprecated, Removed, Fixed (say what the user saw),
  Security. For Deprecated and Removed, name the replacement.
- **Marks** at the start of an entry: `**Breaking:**` (say what to change), `**Setting:**` (with its default; also change
  `settings.env.example`), `**Update:**` (what the reader must do).
- Plain words, short sentences, no marketing. Say what changed for the reader, not how the code does it. Only what is checked.
- Each version names its fredd version in its first sentence, also when it did not change.
- No host names, IPs, dongle serials, places, railroad radio IDs or private issue numbers.

Check (the tests need only Python and git):

```sh
python3 scripts/check-changelog.py
python3 scripts/test_check_changelog.py
```

## Releases

The version is `KIT` in `capture.py` (`X.Y.Z`, semantic versioning). It goes into the files that volunteers send.

1. Compare `git log vLAST..HEAD` (the first time: all commits) with `## [Unreleased]`: each visible change has an entry.
2. Put `## [X.Y.Z] - YYYY-MM-DD` below `## [Unreleased]`, then one plain sentence that says what the version brings and names its
   fredd version. That version must be the same in the `Dockerfile` and in the README.
3. Set `KIT` and the version of the image in `docker-compose.yml`. At the end of the changelog, add the link of the version and let `[Unreleased]` start at `vX.Y.Z`.
4. Run the check, its tests and the made-up capture (README, "For maintainers").
5. Commit "Release X.Y.Z" on a branch, push the branch and open a pull request on Forgejo. Only the owner merges to `main` and makes tags.
6. The tag comes before the merge: the README and the compose file on `main` must not name an image that does not exist yet.
   - The owner puts the annotated tag `vX.Y.Z` on the release commit of the branch. The tag also goes to the public GitHub
     repository. There it starts `.github/workflows/image.yml`, which tests and publishes the image.
   - When the image is published, the owner merges with a merge commit. Do not squash or rebase: the tag must be in `main`.
   - Never move or delete a pushed tag. If the kit has an error, correct it in a new version.
   - GitHub does not have the branch, so the workflow cannot make the image `test` from it. Before the tag, build the image
     yourself and try it with a real dongle, or say in the pull request that nobody did.
   - Run the check again when the tag is there.

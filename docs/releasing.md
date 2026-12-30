# Making a release

GitHub builds the Windows and the Linux package. They are then tried with the real disc, which GitHub does not have, and published as they are.

1. **Set the version** in [release.txt](../launcher/release.txt), in both `Start here.txt` files under [launcher/](../launcher) and in the links of the [README](../README.md), the guides and the [handoff](handoff.md). The [tests](../tests/test_packages.py) compare the first three. If rosters come out better than those of the last release, raise `VERSION` in [jk_roster](../tools/jk_roster/__init__.py), and the **Fighters** page tells the players.
2. **Push a branch named `release-vX.Y.Z`.** The [Packages workflow](../.github/workflows/packages.yml) runs the tests, builds both packages and [tries each without a disc](https://github.com/CodaLilitari/psyq-recomp/blob/a81fe64f469a43939060f96915325640792716b5/tests/check_package.py): on Windows, and on Ubuntu, Debian, Fedora, Arch Linux and openSUSE.
3. **Try the files with the disc.** Download `windows` and `linux` from the run's page. On each system:
   - Install from the original US CUE with default settings. Check both players.
   - In a separate profile, set up with **Native C (no movies)**. Verify there is no Classic player. Run the Native C tests, then add Classic without the original image.
   - Upgrade an installation of the last release without the disc. Compare both card files, settings and disc hashes before and after.
   - Run `python -B tools/check_runs.py --installed --native` and `python -B tools/check_runs.py --installed`. The SDL runs check frames and counters. Check sound separately using [the headless and roster tests](port.md#listen-to-an-import).
   - Build the optional roster from the installed games, use it in a fight and check the imported sounds. Try the screen, sound and controllers available to you. Say which checks used virtual devices.
   - Play a Windows–Linux match on each engine. Check direct play, relay play and rejection of mismatched engines.

4. **Name the files.** `docs/releases/vX.Y.Z.sha256` has the address of the run and the two hashes, `docs/releases/vX.Y.Z.md` the title and the text of the release. See those of [v0.4.0](releases). Commit them on the branch. Changes to pages alone do not build new packages. After a change to anything inside a package, go back to step 2.
5. **Publish.** On the Actions page, run the [Release workflow](../.github/workflows/release.yml) on the branch, with the version. It takes the packages from the run you named, makes sure that nothing in them has changed since, compares the hashes, adds source archives with the toolkit, makes the tag and publishes. Then bring `main` up to the branch.

GitHub keeps the packages of a run for 90 days.

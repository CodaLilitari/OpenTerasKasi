# Making a release

GitHub builds the Windows and the Linux package. They are then tried with the real disc, which GitHub does not have, and published as they are.

1. **Set the version** in [release.txt](../launcher/release.txt), in both `Start here.txt` files under [launcher/](../launcher) and in the links of the [README](../README.md), the guides and the [handoff](handoff.md). The [tests](../tests/test_packages.py) compare the first three. If rosters come out better than those of the last release, raise `VERSION` in [jk_roster](../tools/jk_roster/__init__.py), and the **Fighters** page tells the players.
2. **Push a branch named `release-vX.Y.Z`.** The [Packages workflow](../.github/workflows/packages.yml) runs the tests, builds both packages and [tries each without a disc](https://github.com/CodaLilitari/psyq-recomp/blob/417f4ff98b43dc6514daec44628d67e5e0038bb5/tests/check_package.py): on Windows, and on Ubuntu, Debian, Fedora, Arch Linux and openSUSE.
3. **Try the files with the disc.** Download `windows` and `linux` from the run's page. On each system:
   - a new installation from the disc;
   - an update: open the new package over an installation of the last release, without the disc;
   - all recorded runs on the installed player: `python -B tools/check_runs.py --installed`;
   - the **Fighters** page, with a real Jedi Knight: build a roster and play with it;
   - some play with a screen, sound and gamepads.

   Then an online match between the two.
4. **Name the files.** `docs/releases/vX.Y.Z.sha256` has the address of the run and the two hashes, `docs/releases/vX.Y.Z.md` the title and the text of the release. See those of [v0.4.0](releases). Commit them on the branch. Changes to pages alone do not build new packages. After a change to anything inside a package, go back to step 2.
5. **Publish.** On the Actions page, run the [Release workflow](../.github/workflows/release.yml) on the branch, with the version. It takes the packages from the run you named, makes sure that nothing in them has changed since, compares the hashes, adds source archives with the toolkit, makes the tag and publishes. Then bring `main` up to the branch.

GitHub keeps the packages of a run for 90 days.

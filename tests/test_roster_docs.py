"""The roster's guide names every fighter as the importer makes him."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

try:
    from jk_roster.manifest import ROSTER_SPECS, select_roster
    from jk_roster.movelist import TEMPLATES, carries
except ImportError as error:                # numpy or Pillow is missing
    raise unittest.SkipTest(str(error))

GAMES = {"jkdf2": "Jedi Knight", "mots": "MotS"}


class RosterDocs(unittest.TestCase):
    def setUp(self):
        self.guide = (ROOT / "docs" / "roster.md").read_text(encoding="utf-8")

    def test_table_of_fighters(self):
        rows = [[cell.strip() for cell in line.strip("|\n").split("|")]
                for line in self.guide.splitlines() if re.match(r"\| \d+ \|", line)]
        made = []
        for number, spec in enumerate(ROSTER_SPECS, 1):
            weapon = carries(spec)
            made.append([str(number), spec.name, f"`{spec.id}`", GAMES[spec.source_game], TEMPLATES[spec.template],
                         weapon[0].upper() + weapon[1:]])
        self.assertEqual(rows, made)

    def test_how_many_with_which_game(self):
        for games, what in (((True, True), "all 34"), ((True, False), "23"), ((False, True), "30")):
            count = len(select_roster(*games))
            self.assertIn(str(count), what)
            self.assertRegex(self.guide, rf"\| {what}[ .|]")

    def test_every_fighter_has_his_moves(self):
        moves = (ROOT / "docs" / "roster-moves.md").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"^## ", moves, re.M)), len(ROSTER_SPECS))
        for spec in ROSTER_SPECS:
            weapon = carries(spec)
            self.assertIn(f"*{weapon[0].upper()}{weapon[1:]}; built on {TEMPLATES[spec.template]}.*", moves, spec.id)


if __name__ == "__main__":
    unittest.main()

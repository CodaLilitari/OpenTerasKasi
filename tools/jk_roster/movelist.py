"""The list of moves for the players: what each of the roster can do and how, as text for the pack and as a page."""
from __future__ import annotations

from .sabers import SABERS
from .styles import Built
from .types import FighterSpec
from .weapons import WEAPONS

SIGNS = {"V": "↓", "X": "↘", ">": "→", "Z": "↙", "<": "←", "A": "✕", "B": "○", "C": "□", "D": "△"}
TEMPLATES = {"ho": "Hoar", "hs": "Han Solo", "al": "Arden Lyn", "ch": "Chewbacca", "ls": "Luke Skywalker", "bf": "Boba Fett", "dv": "Darth Vader"}
COLORS = {"dred": "dark red"}
INTEGRAL = {"wampa": "claws", "brown_wampa": "claws", "assassin_droid": "twin pulse cannons",
            "palace_droid": "twin blasters", "gladiator_droid": "twin laser cannons", "loader_droid": "hydraulic arms"}
HOW = ("As for a fighter who looks to the right. Roll through the directions of `↓ ↘ → △` and press the button with the last one; "
       "hold the direction for `→+△`; press the buttons of `△ △` one after another, the next while the blow before it still runs. "
       "R2 draws or stows a carried weapon. ⚡ takes power from the bar.")


def spelled(keys: str) -> str:
    """`VX>D` as arrows and buttons; words between the keys stay. In a chain, `~BC D`, a space is a pause."""
    out, chain = [], False
    for word in keys.split(" "):
        chain = word.startswith("~") or chain and word != "or"
        word = word.removeprefix("~")
        if chain:
            out.append("".join(SIGNS.get(c, c) for c in word))
        elif word and all(c in "+," or c in SIGNS for c in word):
            signs = " ".join(SIGNS.get(c, c) for c in word)
            out.append(signs.replace(" + ", "+").replace(" ,", ","))
        else:
            out.append(word)
    return " ".join(out)


def carries(spec: FighterSpec, weapon: str = "") -> str:
    """What he fights with, in a few words; `weapon` is the one that he got if the games did not have his own."""
    if spec.saber:
        saber = SABERS[spec.saber]
        first, second = (COLORS.get(color, color) for color in saber.colors)
        what = "two lightsabers" if saber.second else "lightsaber in the left hand" if saber.left else "lightsaber"
        return f"{what}, {first}" + (f" ({second} in the second costume)" if second != first else "")
    if spec.template == "ho" and not spec.unarmed:
        return "fighting staff"
    if weapon or spec.weapon:
        return WEAPONS[weapon or spec.weapon].name
    return INTEGRAL.get(spec.id, "bare hands")


Entry = tuple[FighterSpec, Built, str]


def as_text(entries: list[Entry]) -> str:
    """moves.txt of the pack."""
    out = ["The roster's moves", "", HOW.replace("`", ""), ""]
    for spec, built, weapon in entries:
        out += [spec.name, f"  {carries(spec, weapon)}; built on {TEMPLATES[spec.template]}", f"  {built.about}"]
        width = min(24, max(len(spelled(keys)) for keys, _, _ in built.list))
        out += [f"  {spelled(keys):<{width}}  {what}{' ⚡' if power else ''}" for keys, what, power in built.list]
        out.append("")
    return "\n".join(out)


def as_page(entries: list[Entry]) -> str:
    """docs/roster-moves.md."""
    out = ["# What the roster's fighters can do", "",
           "Written by the importer (`--move-list`) from what it puts into the pack; the pack has it as `moves.txt`.", "", HOW, ""]
    for spec, built, weapon in entries:
        out += [f"## {spec.name.title().replace('C-3Po', 'C-3PO').replace('Tie ', 'TIE ').replace('At-At', 'AT-AT').replace('Ig-88', 'IG-88')}", "",
                f"{built.about} *{carries(spec, weapon)[0].upper() + carries(spec, weapon)[1:]}; built on {TEMPLATES[spec.template]}.*", "",
                "| Keys | |", "| :--- | :--- |"]
        out += [f"| {spelled(keys)} | {what[0].upper() + what[1:]}{' ⚡' if power else ''} |" for keys, what, power in built.list]
        out.append("")
    return "\n".join(out)

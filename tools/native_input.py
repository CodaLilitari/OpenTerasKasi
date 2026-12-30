"""Adapt the US recordings for the standalone C player, which starts on the title screen."""
from pathlib import Path


def title_input(script: str, name: str) -> str:
    """Retain the title press at 650 and every following input on its original frame.

    The player does not need this for live controls. Removing the three Start
    presses from recorded input prevents a silent trip into Arcade during a
    test meant for Practice, Versus, Options or Records.
    """
    lines = script.splitlines()
    initial = ["200 START 10", "350 START 10", "500 START 10", "650 START 10"]
    actions = [line.strip() for line in lines if line.strip() and not line.lstrip().startswith("#")]
    if actions[:4] != initial:
        raise ValueError(f"{name}: unexpected input before title")
    return "\n".join(actions[3:]) + "\n"


def without_logos(source: Path, directory: Path) -> Path:
    script = title_input(source.read_text(encoding="utf-8"), source.name)
    target = directory / ("native-" + source.name)
    target.write_text(script, encoding="ascii")
    return target

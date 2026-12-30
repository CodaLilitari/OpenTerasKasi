"""What can be chosen about the picture, in the same words for the launchers' setup script and for a source build.

Nothing here reaches the game: its state, its timing and its saves stay the same (docs/picture.md).
"""


def add_options(parser):
    group = parser.add_argument_group("picture")
    group.add_argument("--widescreen", action="store_true", help="16:9, with more of the arena at both sides")
    group.add_argument("--res-scale", type=int, choices=(1, 2, 4, 8), default=4,
                       help="times the console's resolution (default: 4)")
    group.add_argument("--plain-3d", action="store_true", help="round models to whole pixels, as the console does")
    group.add_argument("--smooth-textures", action="store_true", help="blend the pixels of textures")
    group.add_argument("--display", choices=("new", "aurebesh", "basic", "original"),
                       help="life bars and lettering. new: lightsabers, names in Aurebesh with our letters below; aurebesh: "
                            "without ours; basic: only ours; original: the game's own (default: new, but original at 1x)")
    group.add_argument("--fullscreen", action="store_true", help="start without a window (F11 switches)")


def player_options(args):
    """The same for the player, psyq-recomp's runtime/play.c."""
    # auto: without a graphics driver the player still starts, and draws in software
    options = ["--title", "OpenTerasKasi", "--renderer", "auto", "--aspect", "16:9-wide" if args.widescreen else "4:3",
               "--res-scale", str(args.res_scale)]
    if not args.plain_3d:
        options += ["--option", "smooth=1"]
    display = args.display or ("original" if args.res_scale == 1 else "new")
    if display != "original":
        options += ["--option", f"hud={display}"]       # src/hud.c
    if args.smooth_textures:
        options += ["--texture-filter", "linear"]
    if args.fullscreen:
        options.append("--fullscreen")
    return options

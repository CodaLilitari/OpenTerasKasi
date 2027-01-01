/* What the Linux launcher (psyq-recomp/tools/linux/launcher.c) shows for this game. The same texts and colours as
 * Launcher.cs. banner.png and icon.png are drawn by Launcher.cs and MakeIcon.cs, without disc data: see Artwork.cs. */
#define GAME_NAME "OpenTerasKasi"
/* The player in C beside the translated one, and a sentence about each */
#define GAME_NATIVE "Native C"
#define GAME_NATIVE_TEXT "Native C is the whole game, rewritten in C. For online matches, both players must choose it."
#define GAME_CLASSIC_TEXT "Classic is translated from your disc. For online matches, both players must choose it."
#define GAME_SERIAL "SLUS-00562"
#define GAME_NEED "Choose the US CUE with all 17 tracks. Setup checks and copies them once."
#define GAME_DROP "Drop your CUE sheet here, or paste its path"
#define GAME_FILTER_NAME "US disc CUE sheet"
#define GAME_FILTER "cue"
#define GAME_JOIN "P1 chooses VS MODE on the main menu for two players."
/* A page for the picture. This line explains its first check box. */
#define GAME_PICTURE "Steady 3D keeps fighters from trembling and floor lines straight. Widescreen shows more of the arena."
/* A box on it to leave the movies out */
#define GAME_SKIP_MOVIES "Skip movies"
#define GAME_SKIP_MOVIES_HELP "  --skip-movies                Start at the title and leave out the endings, except online"
/* And a row on it for the new display: its title, the words for --display and what the page calls them. */
#define GAME_DISPLAY "LIFE BARS AND NAMES"
#define GAME_DISPLAY_OPTIONS "new", "aurebesh", "basic", "original"
#define GAME_DISPLAY_NAMES "Aurebesh + readable", "Aurebesh", "Readable", "Original"
/* A page for the fighters that setup_game.py makes from the player's own PC games: --roster plays with them,
 * --build-roster makes them, --roster-state says where the games are. The files are in roster/ beside the game. */
#define GAME_ADDON "roster"
#define GAME_ADDON_FILE "roster/roster.tsv"
#define GAME_ADDON_BUTTON "Fighters"
#define GAME_ADDON_TITLE "Extra fighters and arenas"
#define GAME_ADDON_TEXT "Choose any of your PC games. Build up to 49 fighters and six arenas on this computer."
#define GAME_ADDON_USE "Play with them"
#define GAME_ADDON_NOTE "Up and Down change pages at fighter select. Offline play only."
#define GAME_ADDON_USED "Extra fighters enabled. Press Up and Down at fighter select to change pages."
#define GAME_ADDON_OFFLINE "Online matches use the original roster."
#define GAME_ADDON_READY "49 fighters and 6 arenas are ready."
#define GAME_ADDON_EXAMPLES "/home/kyle/Games/Jedi Knight", "/home/kyle/Games/Mysteries of the Sith", "/home/kyle/Discs/Shadows.iso"
#define GAME_ADDON_HELP "  --build-roster [--jkdf2 FOLDER] [--mots FOLDER] [--sote PATH]\n" \
                        "                               Build fighters from your PC games. Shadows accepts a folder or CD image.\n" \
                        "  --roster                     Play with them"
#define GAME_SOURCE_IMAGE 2
#define GAME_SOURCE_FILTER "cue;iso;bin;img"
#define GAME_SOURCES "--jkdf2", "--mots", "--sote"
#define GAME_SOURCE_NAMES "JEDI KNIGHT: DARK FORCES II", "MYSTERIES OF THE SITH", "SHADOWS OF THE EMPIRE"

#define GAME_BODY 0x0b1725u
#define GAME_FIELD 0x06101cu
#define GAME_EDGE 0x2a425cu
#define GAME_SURFACE 0x102338u
#define GAME_TEXT 0xeff7ffu
#define GAME_SOFT 0xadc1d8u
#define GAME_ACCENT 0x80d6ffu
#define GAME_GOLD 0xffc567u

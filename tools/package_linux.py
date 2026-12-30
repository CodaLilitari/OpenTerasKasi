"""Build the offline Linux x64 setup archive. Run it on Ubuntu 22.04: see docs/linux-launcher.md."""
import sys

import package_windows as shared

if __name__ == "__main__":
    sys.path.insert(0, str(shared.build_play.headless.toolkit() / "tools"))
    import psxpackage
    import psxpackage_linux
    psxpackage_linux.main(shared.ROOT, shared.TITLE, shared.build_play.RUNTIME_SOURCES, shared.sources(),
                          shared.EXTRAS, ports=shared.ports(psxpackage), wheels=shared.WHEELS)

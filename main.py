"""Single entry point for Tunnel Vision (the packaged TunnelVision.exe runs this).

  (no flags)            open the window (elevates through UAC unless FOCUS_DEMO is set)
  --minimized           open the window minimized
  --enforcer            run the background enforcer loop
  --uninstall-check     exit 0 if no focus session is active, 3 if one is
  --uninstall-cleanup   exit 3 and change nothing if a session is active; otherwise remove the hosts
                        block and both scheduled tasks, and exit 0
"""
import sys

import focus_lib as fl


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if "--enforcer" in args:
        return fl.run_enforcer()
    if "--uninstall-check" in args:
        return fl.uninstall_check()
    if "--uninstall-cleanup" in args:
        return fl.uninstall_cleanup()
    import focus_gui  # imported here so the enforcer and uninstall helpers never load the UI stack
    return focus_gui.run(minimized="--minimized" in args)


if __name__ == "__main__":
    sys.exit(main())

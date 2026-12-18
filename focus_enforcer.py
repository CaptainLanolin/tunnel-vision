"""Background enforcer, runnable from source. The loop lives in focus_lib.run_enforcer();
the packaged app runs the same loop with `TunnelVision.exe --enforcer`."""
import sys

import focus_lib as fl

if __name__ == "__main__":
    sys.exit(fl.run_enforcer())

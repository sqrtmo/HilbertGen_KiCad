"""Hilbert Curve Generator - KiCad IPC API action plugin entry point.

KiCad starts this script in the plugin's own virtual environment and passes the
API socket and token through KICAD_API_SOCKET / KICAD_API_TOKEN, which
kipy.KiCad() reads automatically.
"""

import os
import sys
import tempfile
import traceback

LOG_FILE = os.path.join(tempfile.gettempdir(), "HilbertGen.log")


def main():
    import wx
    from kipy import KiCad

    import gui

    app = wx.App(False)
    try:
        board = KiCad().get_board()
    except Exception as e:
        gui.msg("Hilbert Curve Generator",
                "Could not connect to the PCB editor.\n"
                "Open a board in the PCB editor and make sure the API server is enabled\n"
                "(Preferences > Plugins > Enable KiCad API).\n\n" + str(e))
        return

    dlg = gui.SimpleGui(None, board)
    dlg.Raise()
    dlg.ShowModal()
    dlg.Destroy()
    app.Destroy()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # the plugin runs in its own process: keep a log in the temp folder, not the install folder
        with open(LOG_FILE, "w") as f:
            f.write(traceback.format_exc())
        sys.stderr.write(traceback.format_exc())
        sys.exit(1)

#!/usr/bin/env python3

# Build options for the Windows executable: python -m nuitka main.py
# nuitka-project: --standalone
# nuitka-project: --assume-yes-for-downloads
# nuitka-project: --enable-plugin=pyqt6
# nuitka-project: --windows-console-mode=disable
# nuitka-project: --windows-icon-from-ico={MAIN_DIRECTORY}/assets/icons/icon.ico
# nuitka-project: --output-dir={MAIN_DIRECTORY}/build
# nuitka-project: --output-filename=HyperDrive
# Loaded by name: the Socket.IO server's async mode and uvicorn's protocols and event loops
# nuitka-project: --include-module=engineio.async_drivers.asgi
# nuitka-project: --include-package=uvicorn
# The player database admin page's templates, static files and Jinja extension
# nuitka-project: --include-package-data=sqladmin
# nuitka-project: --include-module=jinja2.ext

import asyncio
import multiprocessing
import os
import signal
import sys

# Before anything imports Qt
os.environ["QT_API"] = "PyQt6"


if __name__ == "__main__":
    # Frozen executable fix: a child process of the executable (multiprocessing
    # helpers) stops here, before the whole application is loaded
    multiprocessing.freeze_support()

    from qasync import QEventLoop

    import src

    try:
        loop = QEventLoop(src.App)
        asyncio.set_event_loop(loop)
        window = src.Window(loop)
        try:
            loop.add_signal_handler(signal.SIGINT, lambda: window.close())
            loop.add_signal_handler(signal.SIGTERM, lambda: window.close())
        except NotImplementedError:  # windows...
            pass

        # To run synchronously, you would do something like the following:
        # sys.exit(src.App.exec())

        # Since this is a QEventLoop, afaik it will run App.exec() in the background.
        with loop:
            loop.run_forever()

    except asyncio.exceptions.CancelledError:
        sys.exit(255)
    except RuntimeError:
        sys.exit(255)

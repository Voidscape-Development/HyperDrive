"""System messages, shown in the main window's bottom bar: each for its
own time, and a new one replaces the one shown."""

from qtpy.QtCore import QObject, Signal


class _Signals(QObject):
    message = Signal(str, int)


signals = _Signals()


def ShowStatus(text, seconds=5):
    """Shows a message for `seconds` (0: until the next one), from any thread."""
    signals.message.emit(" ".join(str(text).split()), int(seconds * 1000))

# Checks the cache of the skins' picker icons: made once, used again while
# the asset is the same, and made again when the file or its crop changes.
# Run from the repository root: python test/test_skin_icon_cache.py
import os
import sys
import tempfile
import time
import types

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.abspath("."))
# Import only the modules needed, not the whole application
for name, path in [("src", "src"), ("src.Helpers", "src/Helpers")]:
    package = types.ModuleType(name)
    package.__path__ = [os.path.abspath(path)]
    sys.modules[name] = package

from PIL import Image
from qtpy.QtWidgets import QApplication

app = QApplication.instance() or QApplication(sys.argv)

from src.GameAssetManager import SKIN_ICON_SIZE, SkinIconPath


def TestCache():
    with tempfile.TemporaryDirectory() as root:
        cache = os.path.join(root, "cache")
        source = os.path.join(root, "mario_00.png")
        Image.new("RGBA", (400, 300), (255, 0, 0, 255)).save(source)
        asset = {"asset": source, "eyesight": {"x": 200, "y": 150}}

        path = SkinIconPath(asset, cache)
        with Image.open(path) as icon:
            assert icon.size == SKIN_ICON_SIZE, icon.size
        made = os.stat(path).st_mtime_ns

        # Same asset: the same file, not made again
        assert SkinIconPath(dict(asset), cache) == path
        assert os.stat(path).st_mtime_ns == made

        # Another crop or a changed file: a new icon
        assert SkinIconPath({**asset, "eyesight": {"x": 10, "y": 10}}, cache) != path
        time.sleep(0.01)
        Image.new("RGBA", (400, 300), (0, 0, 255, 255)).save(source)
        assert SkinIconPath(asset, cache) != path
        # Nothing half-written left behind
        assert not [f for f in os.listdir(cache) if f.endswith(".tmp")]


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("Test")]
    for test in tests:
        test()
        print(f"{test.__name__}: OK")

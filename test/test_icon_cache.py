# Checks the cache of the skins' and stages' picker icons: made once, used again while
# the asset is the same, made again when the file or its crop changes, and
# pruned when not used for a while.
# Run from the repository root: python test/test_icon_cache.py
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

from src.GameAssetManager import (
    SKIN_ICON_SIZE,
    PruneIconCache,
    SkinIconPath,
    StageIconPath,
)


def TestCache():
    with tempfile.TemporaryDirectory() as root:
        cache = os.path.join(root, "cache")
        source = os.path.join(root, "mario_00.png")
        Image.new("RGBA", (400, 300), (255, 0, 0, 255)).save(source)
        asset = {"asset": source, "eyesight": {"x": 200, "y": 150}}

        path = SkinIconPath(asset, cache)
        with Image.open(path) as icon:
            assert icon.size == SKIN_ICON_SIZE, icon.size
        # Marked, to tell whether it's made again
        with open(path, "ab") as f:
            f.write(b"mark")

        # Same asset: the same file, not made again
        assert SkinIconPath(dict(asset), cache) == path
        with open(path, "rb") as f:
            assert f.read().endswith(b"mark")

        # Another crop or a changed file: a new icon
        assert SkinIconPath({**asset, "eyesight": {"x": 10, "y": 10}}, cache) != path
        time.sleep(0.01)
        Image.new("RGBA", (400, 300), (0, 0, 255, 255)).save(source)
        assert SkinIconPath(asset, cache) != path
        # Nothing half-written left behind
        assert not [f for f in os.listdir(cache) if f.endswith(".tmp")]


def TestStage():
    with tempfile.TemporaryDirectory() as root:
        cache = os.path.join(root, "cache")
        source = os.path.join(root, "battlefield.png")
        Image.new("RGBA", (400, 200), (0, 255, 0, 255)).save(source)
        path = StageIconPath(source, cache)
        with Image.open(path) as icon:
            assert icon.size == (64, 32), icon.size
        assert StageIconPath(source, cache) == path
        # The same file as a skin is another icon
        assert SkinIconPath({"asset": source}, cache) != path


def TestPrune():
    with tempfile.TemporaryDirectory() as root:
        cache = os.path.join(root, "cache")
        PruneIconCache(cache)  # No cache yet: nothing to do
        sources = []
        for name in ("used", "unused"):
            sources.append(os.path.join(root, name + ".png"))
            Image.new("RGBA", (100, 100)).save(sources[-1])
        used, unused = (StageIconPath(source, cache) for source in sources)
        partial = os.path.join(cache, "left.png.1.tmp")
        open(partial, "wb").close()
        old = time.time() - 31 * 24 * 60 * 60
        for path in (used, unused, partial):
            os.utime(path, (old, old))
        # Used again since: kept, the others deleted
        assert StageIconPath(sources[0], cache) == used
        PruneIconCache(cache)
        assert os.listdir(cache) == [os.path.basename(used)]


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("Test")]
    for test in tests:
        test()
        print(f"{test.__name__}: OK")

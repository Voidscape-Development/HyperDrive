# Checks the asset pack editor's helper: the games, packs and images found,
# reading and setting eyesights, copying a pack and bringing a copy up to
# date with the pack it was copied from.
# Run from the repository root: python test/test_asset_pack_editor.py
import json
import os
import sys
import tempfile
import types

sys.path.insert(0, os.path.abspath("."))
# Import only the modules needed, not the whole application
package = types.ModuleType("src")
package.__path__ = [os.path.abspath("src")]
sys.modules["src"] = package
helpers = types.ModuleType("src.Helpers")
helpers.__path__ = [os.path.abspath("src/Helpers")]
sys.modules["src.Helpers"] = helpers

from src.Helpers.AssetPackHelper import *


def MakeGame(root):
    files = {
        "base_files/config.json": {
            "name": "Game",
            "character_to_codename": {
                "Mario": {"codename": "mario"},
                "Dr. Mario": {"codename": "mario_dr"},
            },
        },
        "base_files/icon/config.json": {"prefix": "icon_", "postfix": "_", "type": ["icon"]},
        "full/config.json": {
            "name": "Full",
            "prefix": "full_",
            "postfix": "_",
            "type": ["full"],
            "eyesights": {"mario": {"0": {"x": 10, "y": 20}}},
        },
        "stages/config.json": {"type": ["stage_icon"]},
    }
    for path, config in files.items():
        full = os.path.join(root, "game", path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as f:
            json.dump(config, f)
    for file in ("full_mario_0.png", "full_mario_1.png", "full_mario_dr_0.png", "other.png"):
        open(os.path.join(root, "game", "full", file), "w").close()
    os.makedirs(os.path.join(root, "not_a_game"))


def Test():
    with tempfile.TemporaryDirectory() as root:
        MakeGame(root)
        assert Games(root) == {"game": "Game"}
        assert Characters("game", root) == {"mario": "Mario", "mario_dr": "Dr. Mario"}
        assert Packs("game", root) == {"full": "Full", "base_files/icon": "base_files/icon"}
        assert PackImages("game", "full", root) == [
            ("mario", 0, "full_mario_0.png"),
            ("mario", 1, "full_mario_1.png"),
            ("mario_dr", 0, "full_mario_dr_0.png"),
        ]

        config = ReadConfig("game", "full", root)
        assert Eyesight(config, "mario", 0) == ({"x": 10, "y": 20}, True)
        # A skin without one has the character's first
        assert Eyesight(config, "mario", 1) == ({"x": 10, "y": 20}, False)
        assert Eyesight(config, "mario_dr", 0) == (None, False)
        SetEyesight(config, "mario", 1, (5.0, 6))
        SetEyesight(config, "mario_dr", 0, (1, 2))
        SetEyesight(config, "mario_dr", 0, None)
        SetEyesight(config, "nobody", 0, None)
        assert config["eyesights"] == {"mario": {"0": {"x": 10, "y": 20}, "1": {"x": 5, "y": 6}}}

        # A copy is a pack of its own; the original keeps its eyesights
        assert CopyPack("game", "full", "My Full!", root) == "my_full"
        assert Packs("game", root)["my_full"] == "My Full!"
        WriteConfig("game", "my_full", config, root)
        assert len(PackImages("game", "my_full", root)) == 3
        assert Eyesight(ReadConfig("game", "my_full", root), "mario", 1)[1]
        assert not Eyesight(ReadConfig("game", "full", root), "mario", 1)[1]
        for name, error in (
            ("My Full", FileExistsError),
            ("!!", ValueError),
            ("Base Files", ValueError),
        ):
            try:
                CopyPack("game", "full", name, root)
                assert False, name
            except error:
                pass

        # An update brings what's new in the source, and keeps the copy's changes
        def path(*parts):
            return os.path.join(root, "game", *parts)

        assert Source("game", "my_full", root) == "full" and Source("game", "full", root) is None
        theirs = ReadConfig("game", "full", root)
        theirs["version"] = 2
        theirs["eyesights"] = {
            "mario": {"0": {"x": 11, "y": 21}},
            "mario_dr": {"0": {"x": 3, "y": 4}},
        }
        WriteConfig("game", "full", theirs, root)
        ours = ReadConfig("game", "my_full", root)
        SetEyesight(ours, "mario", 0, (7, 8))
        ours["name"] = "My Full!"
        WriteConfig("game", "my_full", ours, root)
        for file, text, mtime in (
            ("full/full_mario_0.png", "new", 2000),
            ("full/full_mario_1.png", "new", 2000),
            ("full/full_luigi_0.png", "new", 2000),
            ("my_full/full_mario_1.png", "mine", 3000),
        ):
            with open(path(file), "w") as f:
                f.write(text)
            os.utime(path(file), (mtime, mtime))
        assert UpdateCopies("game", "full", root) == ["my_full"]
        assert ReadConfig("game", "my_full", root) == {
            **theirs,
            "name": "My Full!",
            "eyesights": {
                "mario": {"0": {"x": 7, "y": 8}, "1": {"x": 5, "y": 6}},
                "mario_dr": {"0": {"x": 3, "y": 4}},
            },
        }

        def read(file):
            return open(path("my_full", file)).read()

        assert [read(f"full_{f}.png") for f in ("mario_0", "mario_1", "luigi_0")] == [
            "new",
            "mine",
            "new",
        ]
        # Nothing new the second time, and the source's later changes still arrive
        assert UpdatePack("game", "my_full", root) == 0
        del theirs["eyesights"]["mario_dr"]
        WriteConfig("game", "full", theirs, root)
        UpdatePack("game", "my_full", root)
        assert "mario_dr" not in ReadConfig("game", "my_full", root)["eyesights"]
        # A copy of a pack in the base files is updated with them
        CopyPack("game", "base_files/icon", "Icons", root)
        assert UpdateCopies("game", "base_files", root) == ["icons"]
        assert UpdateCopies("nothing", "full", root) == []
    print("Test: OK")


if __name__ == "__main__":
    Test()

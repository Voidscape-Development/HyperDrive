"""Copying a game's asset pack and editing a pack's eyesights (where each
character's eyes are, which the layouts center on), for the asset pack
editor. No Qt here, so it can be tested on its own.

A pack is user_data/games/<game>/<pack>/ (or base_files/<pack>/) with a
config.json; its images are <prefix><codename><postfix><skin>.<ext> and its
eyesights {codename: {skin: {"x", "y"}}}, in the image's pixels.

A copy has a source.json too: the pack it was copied from, with that pack's
config and files' modification times as they were when it was last brought
up to date, which tell what the copy changed from what its source did."""

import json
import os
import re
import shutil

GAMES_DIR = "./user_data/games"
BASE_FILES = "base_files"
SOURCE_FILE = "source.json"
_GONE = object()
# Packs that don't picture characters
SKIPPED_TYPES = {"stage_icon", "variant_icon"}


def _Read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def ReadConfig(game, pack, gamesDir=GAMES_DIR):
    return _Read(os.path.join(gamesDir, game, pack, "config.json"))


def WriteConfig(game, pack, config, gamesDir=GAMES_DIR, file="config.json"):
    with open(os.path.join(gamesDir, game, pack, file), "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


def Games(gamesDir=GAMES_DIR):
    """{game: its name}, of the games with base files."""
    games = {}
    for game in sorted(os.listdir(gamesDir)) if os.path.isdir(gamesDir) else []:
        try:
            games[game] = ReadConfig(game, BASE_FILES, gamesDir).get("name") or game
        except (OSError, ValueError):
            pass
    return games


def Characters(game, gamesDir=GAMES_DIR):
    """{codename: the character's name}."""
    characters = ReadConfig(game, BASE_FILES, gamesDir).get("character_to_codename") or {}
    return {c["codename"]: name for name, c in characters.items() if c.get("codename")}


def Packs(game, gamesDir=GAMES_DIR):
    """{pack: its name}, of the game's packs that picture characters."""
    root = os.path.join(gamesDir, game)
    packs = {}
    for folder in ("", BASE_FILES):
        for name in sorted(os.listdir(os.path.join(root, folder))):
            pack = f"{folder}/{name}" if folder else name
            try:
                config = ReadConfig(game, pack, gamesDir)
            except (OSError, ValueError):
                continue
            types = config.get("type") or []
            if pack != BASE_FILES and not SKIPPED_TYPES & set(
                [types] if isinstance(types, str) else types
            ):
                packs[pack] = config.get("name") or pack
    return packs


def PackImages(game, pack, gamesDir=GAMES_DIR):
    """The pack's character images: [(codename, skin, file name)], by
    character and skin."""
    config = ReadConfig(game, pack, gamesDir)
    # The longest codename first: one can start with another
    codenames = sorted(Characters(game, gamesDir), key=len, reverse=True)
    pattern = re.compile(
        re.escape(config.get("prefix", ""))
        + f"({'|'.join(map(re.escape, codenames))})"
        + re.escape(config.get("postfix", ""))
        + r"([0-9]*)\.[A-Za-z0-9]+"
    )
    images = []
    for file in os.listdir(os.path.join(gamesDir, game, pack)):
        match = pattern.fullmatch(file)
        if match and codenames:
            images.append((match[1], int(match[2] or 0), file))
    return sorted(images)


def Eyesight(config, codename, skin):
    """The skin's eyesight and whether it's its own: without one, a skin has
    the character's first (as GameAssetManager.GetCharacterAssets)."""
    eyesights = (config.get("eyesights") or {}).get(codename) or {}
    if str(skin) in eyesights:
        return eyesights[str(skin)], True
    return next(iter(eyesights.values()), None), False


def SetEyesight(config, codename, skin, point):
    """Sets the skin's eyesight in the config, or removes it (point None)."""
    eyesights = config.setdefault("eyesights", {})
    if point is None:
        eyesights.get(codename, {}).pop(str(skin), None)
        if not eyesights.get(codename):
            eyesights.pop(codename, None)
    else:
        eyesights.setdefault(codename, {})[str(skin)] = {"x": int(point[0]), "y": int(point[1])}


def Merge(base, ours, theirs):
    """theirs, with what ours changed from base: each key on its own, in
    dicts within dicts."""
    if all(isinstance(v, dict) for v in (base, ours, theirs)):
        merged = {
            k: Merge(base.get(k, _GONE), ours.get(k, _GONE), theirs.get(k, _GONE))
            for k in {**theirs, **ours}
        }
        return {k: v for k, v in merged.items() if v is not _GONE}
    return theirs if ours == base else ours


def _Files(path):
    """{file: when it was modified} of a pack's files, but its configs."""
    return {
        os.path.relpath(os.path.join(folder, f), path): os.stat(os.path.join(folder, f)).st_mtime_ns
        for folder, _dirs, files in os.walk(path)
        for f in files
        if f not in ("config.json", SOURCE_FILE)
    }


def Source(game, pack, gamesDir=GAMES_DIR):
    """The pack this one is a copy of, None if it isn't a copy or that pack
    is gone."""
    try:
        source = _Read(os.path.join(gamesDir, game, pack, SOURCE_FILE))["pack"]
        ReadConfig(game, source, gamesDir)
        return source
    except (OSError, ValueError, KeyError, TypeError):
        return None


def UpdatePack(game, pack, gamesDir=GAMES_DIR):
    """Brings a copy up to date with the pack it was copied from, keeping what
    the copy changed: its config's values (eyesights, name...) that aren't
    the source's old ones, and the files that were replaced in it. Returns
    how many files were copied."""
    path = os.path.join(gamesDir, game, pack)
    source = _Read(os.path.join(path, SOURCE_FILE))
    origin = os.path.join(gamesDir, game, source["pack"])
    theirs = ReadConfig(game, source["pack"], gamesDir)
    copied = 0
    for file, mtime in _Files(origin).items():
        target = os.path.join(path, file)
        known = source["files"].get(file)
        # Only what changed in the source, over a file that's still the source's
        if mtime != known and (not os.path.exists(target) or os.stat(target).st_mtime_ns == known):
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(os.path.join(origin, file), target)
            source["files"][file] = mtime
            copied += 1
    WriteConfig(
        game, pack, Merge(source["config"], ReadConfig(game, pack, gamesDir), theirs), gamesDir
    )
    WriteConfig(game, pack, {**source, "config": theirs}, gamesDir, SOURCE_FILE)
    return copied


def UpdateCopies(game, pack, gamesDir=GAMES_DIR):
    """Brings the pack's copies up to date, as when it's downloaded again.
    Returns them."""
    root = os.path.join(gamesDir, game)
    copies = [
        copy
        for copy in (sorted(os.listdir(root)) if os.path.isdir(root) else [])
        # Base files are downloaded as one, with the packs in them
        if (Source(game, copy, gamesDir) or "").split("/")[: pack.count("/") + 1] == pack.split("/")
    ]
    for copy in copies:
        UpdatePack(game, copy, gamesDir)
    return copies


def CopyPack(game, pack, name, gamesDir=GAMES_DIR):
    """Copies a pack as a pack of its own called name, which asset updates
    leave alone. Returns its folder. ValueError if the name leaves no folder
    name, FileExistsError if there's one already."""
    folder = re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_").lower()
    if not folder or folder == BASE_FILES:
        raise ValueError(name)
    target = os.path.join(gamesDir, game, folder)
    if os.path.exists(target):
        raise FileExistsError(folder)
    shutil.copytree(os.path.join(gamesDir, game, pack), target)
    config = ReadConfig(game, folder, gamesDir)
    source = {"pack": pack, "config": dict(config), "files": _Files(target)}
    WriteConfig(game, folder, source, gamesDir, SOURCE_FILE)
    config["name"] = name.strip()
    WriteConfig(game, folder, config, gamesDir)
    return folder

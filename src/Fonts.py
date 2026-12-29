# The fonts HyperDrive's window and the layouts can use: the ones that come
# with HyperDrive (layout/fonts), the ones the user added (user_data/fonts)
# and the system's. A theme stores a font as "Family", or "Family:600",
# "Family:600i" or "Family:i" with a style picked (see ParseFont).
#
# The first two are font files, so the layouts load them wherever OBS runs:
# Fonts.Faces() gives the @font-face rules globals.js adds. A system font
# only shows in a layout where it's installed.
import base64
import os
import re
import shutil
import struct
from dataclasses import dataclass, field

from qtpy.QtGui import QFont, QFontDatabase, QGuiApplication

BUNDLED_DIR = "./layout/fonts"
USER_DIR = "./user_data/fonts"
EXTENSIONS = (".ttf", ".otf")

SOURCE_BUNDLED = "bundled"
SOURCE_IMPORTED = "imported"
SOURCE_SYSTEM = "system"


@dataclass
class Face:
    # A variable font's is (lightest, heaviest)
    weight: int | tuple
    italic: bool
    # The font file, or None for a system font, which has its style's name
    path: str | None = None
    style: str = ""

    def Distance(self, weight):
        low, high = self.weight if isinstance(self.weight, tuple) else (self.weight,) * 2
        return max(low - weight, weight - high, 0)


@dataclass
class Family:
    name: str
    source: str
    faces: list = field(default_factory=list)
    monospaced: bool = False

    def Weights(self):
        """The weights to pick from, in hundreds"""
        weights = set()
        for face in self.faces:
            if isinstance(face.weight, tuple):
                weights.update(w for w in range(100, 1000, 100) if not face.Distance(w))
            else:
                weights.add(face.weight)
        return sorted(weights)

    def HasItalic(self):
        return any(face.italic for face in self.faces)

    def Variable(self):
        return any(isinstance(face.weight, tuple) for face in self.faces)

    def Nearest(self, weight, italic):
        faces = [f for f in self.faces if f.italic == italic] or self.faces
        return min(faces, key=lambda f: f.Distance(weight))


def _Hundreds(weight):
    return max(100, min(900, round(weight / 100) * 100))


def ReadFont(path):
    """A .ttf or .otf file's (family, weight or (lightest, heaviest) of a
    variable font, italic, monospaced). Raises ValueError if it isn't one."""
    try:
        with open(path, "rb") as f:
            kind, count = struct.unpack(">4sH", f.read(6))
            if kind not in (b"\0\1\0\0", b"OTTO", b"true"):
                raise ValueError("Not a font file")
            f.seek(12)
            directory = f.read(16 * count)
            tables = {}
            for i in range(count):
                tag, _sum, offset, length = struct.unpack_from(">4s3I", directory, 16 * i)
                tables[tag] = (offset, min(length, 1 << 20))

            def Table(tag):
                f.seek(tables[tag][0])
                return f.read(tables[tag][1])

            names, os2, post = Table(b"name"), Table(b"OS/2"), Table(b"post")
            fvar = Table(b"fvar") if b"fvar" in tables else b""

        # The typographic family (16) rather than the one of each weight (1),
        # in English when it has several
        found = {}
        count, start = struct.unpack_from(">HH", names, 2)
        for i in range(count):
            platform, _enc, language, nameId, length, offset = struct.unpack_from(
                ">6H", names, 6 + 12 * i
            )
            if nameId in (1, 2, 16, 17) and (language in (0, 0x409) or nameId not in found):
                raw = names[start + offset : start + offset + length]
                found[nameId] = raw.decode("mac_roman" if platform == 1 else "utf-16-be", "ignore")
        family = (found.get(16) or found.get(1) or "").strip()
        if not family:
            raise ValueError("The font has no name")

        weight = struct.unpack_from(">H", os2, 4)[0]
        if weight in (250, 275):
            # Thin and ExtraLight as older fonts have them, for Windows' sake:
            # told apart by the style's name
            style = (found.get(17) or found.get(2) or "").lower()
            weight = 100 if "thin" in style or "hairline" in style else 200
        weight = _Hundreds(weight)
        italic = bool(struct.unpack_from(">H", os2, 62)[0] & 1)
        if fvar:
            axes, _, count, size = struct.unpack_from(">4H", fvar, 4)
            for i in range(count):
                tag, low, _default, high = struct.unpack_from(">4s3i", fvar, axes + size * i)
                if tag == b"wght":
                    weight = (low / 65536, high / 65536)
        return family, weight, italic, bool(struct.unpack_from(">I", post, 12)[0])
    except (OSError, struct.error, KeyError) as e:
        raise ValueError(str(e))


def ParseFont(value):
    """A theme's font as (family, weight or 0 for the layout's or window's
    own, italic)"""
    family, weight, italic = re.fullmatch(
        r"(.*?)(?::(\d{3})?(i)?)?", (value or "").strip(), re.S
    ).groups()
    return family.strip(), int(weight or 0), bool(italic)


def FormatFont(family, weight=0, italic=False):
    style = f"{weight or ''}{'i' if italic else ''}"
    return f"{family}:{style}" if family and style else family


def _Key(name):
    return name.replace(" ", "").lower()


class Fonts:
    # path -> ReadFont()'s, None for a file that isn't a font
    _files = {}
    # path -> (Qt's id, the families Qt has it as), once Qt needed it
    _registered = {}
    _families = None

    # =====================================================
    # THE FONTS THERE ARE
    # =====================================================
    @staticmethod
    def Refresh():
        """Looks again for font files and system fonts"""
        Fonts._families = None

    @staticmethod
    def Families():
        """{name: Family}: HyperDrive's, the user's, then the system's"""
        if Fonts._families is not None:
            return Fonts._families
        families = {}
        for folder, source in ((BUNDLED_DIR, SOURCE_BUNDLED), (USER_DIR, SOURCE_IMPORTED)):
            found = {}
            for root, _dirs, names in os.walk(folder):
                for name in names:
                    path = os.path.join(root, name).replace("\\", "/")
                    if not name.lower().endswith(EXTENSIONS):
                        continue
                    if path not in Fonts._files:
                        try:
                            Fonts._files[path] = ReadFont(path)
                        except ValueError:
                            Fonts._files[path] = None
                    if Fonts._files[path]:
                        name, weight, italic, monospaced = Fonts._files[path]
                        family = found.setdefault(name, Family(name, source))
                        family.faces.append(Face(weight, italic, path))
                        family.monospaced = monospaced
            for name in sorted(found, key=str.lower):
                families.setdefault(name, found[name])

        # Qt lists the files it loaded too, some under a family for each weight
        ours = {_Key(name) for name in families} | {
            _Key(name) for _id, names in Fonts._registered.values() for name in names
        }
        # Qt only has the system's with an application running
        for name in QFontDatabase.families() if QGuiApplication.instance() else []:
            if _Key(name) in ours or QFontDatabase.isPrivateFamily(name):
                continue
            family = Family(name, SOURCE_SYSTEM, monospaced=QFontDatabase.isFixedPitch(name))
            for style in QFontDatabase.styles(name):
                weight = _Hundreds(int(QFontDatabase.weight(name, style)))
                family.faces.append(Face(weight, QFontDatabase.italic(name, style), style=style))
            if family.faces:
                families[name] = family
        Fonts._families = families
        return families

    @staticmethod
    def Family(name):
        """The family of that name, or written without spaces as the layouts'
        own fonts are (NotoSans). None for one that isn't on this computer."""
        families = Fonts.Families()
        if name in families:
            return families[name]
        return next((f for f in families.values() if _Key(f.name) == _Key(name)), None)

    # =====================================================
    # IN HYPERDRIVE'S WINDOW
    # =====================================================
    @staticmethod
    def QtName(family, weight=400, italic=False):
        """The name Qt has the family as, once it has loaded its files"""
        if family.source == SOURCE_SYSTEM:
            return family.name
        for face in family.faces:
            if face.path not in Fonts._registered:
                id = QFontDatabase.addApplicationFont(face.path)
                names = QFontDatabase.applicationFontFamilies(id)
                Fonts._registered[face.path] = (id, names or [family.name])
        # The file's own name: some systems have each weight as a family
        return Fonts._registered[family.Nearest(weight, italic).path][1][0]

    @staticmethod
    def QtFont(value, base=None, bold=None):
        """A theme's font as a QFont, starting from base. bold, when given,
        is what a layout's text asks for: normal or bold, moved by the
        picked weight as the layouts do (see Faces)."""
        name, weight, italic = ParseFont(value)
        font = QFont(base) if base is not None else QFont()
        if bold is not None:
            weight = max(100, min(900, (700 if bold else 400) + (weight or 400) - 400))
        if name:
            family = Fonts.Family(name)
            font.setFamily(Fonts.QtName(family, weight or 400, italic) if family else name)
        if weight:
            font.setWeight(QFont.Weight(weight))
        if italic:
            font.setItalic(True)
        return font

    # =====================================================
    # IN THE LAYOUTS
    # =====================================================
    @staticmethod
    def Faces(value):
        """The @font-face rules a layout needs for a theme's font, as
        [{"family", "weight", "style", "src" or "local", "variation"}].

        Without a style picked, a font file's are its own. With one, the
        picked weight becomes the layouts' normal (400) and every other
        weight moves as far, so bold text is still bolder; italic makes all
        of it italic. A system font only gets rules for a picked style."""
        name, weight, italic = ParseFont(value)
        # By its exact name only: main.css has the layouts' own (NotoSans)
        family = Fonts.Families().get(name)
        styled = bool(weight or italic)
        if not family or (family.source == SOURCE_SYSTEM and not styled):
            return []

        def Rule(face, slot, slant, variation=None):
            rule = {"family": name, "weight": slot, "style": "italic" if slant else "normal"}
            if face.path:
                rule["src"] = os.path.relpath(face.path).replace(os.sep, "/")
            else:
                # The style's full name, or the family at its own weight
                regular = face.style.lower() in ("regular", "normal", "book", "roman")
                rule["local"] = [name if regular else f"{name} {face.style}", name]
            if variation:
                rule["variation"] = variation
            return rule

        if not styled:
            return [
                Rule(
                    face,
                    "%d %d" % face.weight if isinstance(face.weight, tuple) else str(face.weight),
                    face.italic,
                )
                for face in family.faces
            ]
        rules = []
        for slant in (False, True):
            if slant and not family.HasItalic():
                break
            for slot in range(100, 1000, 100):
                target = max(100, min(900, slot + (weight or 400) - 400))
                face = family.Nearest(target, slant or italic)
                # A variable font at that weight, or its nearest
                variation = None
                if isinstance(face.weight, tuple):
                    variation = round(max(face.weight[0], min(face.weight[1], target)))
                rules.append(Rule(face, str(slot), slant, variation))
        return rules

    # =====================================================
    # THE USER'S FONT FILES
    # =====================================================
    @staticmethod
    def Import(path):
        """Copies a font file to user_data/fonts. Returns its family's name.
        Raises ValueError if it isn't a font."""
        if not path.lower().endswith(EXTENSIONS):
            raise ValueError("Not a .ttf or .otf file")
        name = ReadFont(path)[0]
        os.makedirs(USER_DIR, exist_ok=True)
        target = os.path.join(USER_DIR, os.path.basename(path))
        try:
            if os.path.abspath(path) != os.path.abspath(target):
                shutil.copyfile(path, target)
        except OSError as e:
            raise ValueError(str(e))
        Fonts.Refresh()
        return name

    @staticmethod
    def Remove(family):
        """Deletes the files of a font the user added"""
        for face in family.faces if family.source == SOURCE_IMPORTED else []:
            if face.path in Fonts._registered:
                QFontDatabase.removeApplicationFont(Fonts._registered.pop(face.path)[0])
            Fonts._files.pop(face.path, None)
            try:
                os.remove(face.path)
            except OSError:
                pass
        Fonts.Refresh()

    @staticmethod
    def Embed(values):
        """{file name: its bytes in base64} of the fonts the user added that
        these theme fonts use, to go in an exported theme"""
        files = {}
        for value in values:
            family = Fonts.Family(ParseFont(value)[0])
            for face in family.faces if family and family.source == SOURCE_IMPORTED else []:
                with open(face.path, "rb") as f:
                    files[os.path.basename(face.path)] = base64.b64encode(f.read()).decode()
        return files

    @staticmethod
    def Install(files):
        """Adds the fonts of an imported theme (see Embed). A file that's
        already there is kept, and one that isn't a font is left out."""
        if not isinstance(files, dict) or not files:
            return
        os.makedirs(USER_DIR, exist_ok=True)
        for name, data in files.items():
            path = os.path.join(USER_DIR, os.path.basename(str(name).replace("\\", "/")))
            if not path.lower().endswith(EXTENSIONS) or os.path.exists(path):
                continue
            try:
                with open(path, "wb") as f:
                    f.write(base64.b64decode(data))
                ReadFont(path)
            except (ValueError, TypeError, OSError):
                if os.path.exists(path):
                    os.remove(path)
        Fonts.Refresh()

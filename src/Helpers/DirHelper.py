from pathlib import Path

# Nuitka sets __compiled__ in compiled modules; its bundled files are kept
# next to them, under the folder that holds src
is_in_bundle = "__compiled__" in globals()
bundle_dir = Path(__file__).resolve().parents[2]
current_dir = Path.cwd()


def ResolvePath(full_path):
    full_file = Path(current_dir, full_path)
    file_does_exist = full_file.exists()
    if not file_does_exist and is_in_bundle:
        full_file = Path(bundle_dir, full_path)

    full_file = str(full_file.resolve())
    # UNCOMMENT LINE BELOW FOR DEV LOGGING
    # logger.info(f"load: {full_file} [full_path={full_path}, exists={file_does_exist}, cwd={current_dir}]")
    return full_file

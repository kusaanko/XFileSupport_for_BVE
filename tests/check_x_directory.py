"""指定ディレクトリの .x を検査する / Check .x files in a directory.

Usage: python tests/check_x_directory.py DIRECTORY
"""

import argparse
import os
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import src  # noqa: E402


def check_directory(directory):
    errors = []
    empty = []
    opened = []
    collections = (
        bpy.data.objects,
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.images,
    )

    def walk_error(error):
        errors.append((error.filename, str(error)))

    for root, dirs, files in os.walk(directory, onerror=walk_error):
        dirs.sort()
        for name in sorted(files):
            if Path(name).suffix.lower() != ".x":
                continue
            path = Path(root) / name
            before = [set(collection) for collection in collections]
            try:
                result = getattr(bpy.ops, "import").directx_x_for_bve(
                    filepath=str(path), remove_all=False
                )
                if result != {"FINISHED"}:
                    raise RuntimeError(f"Import returned {result}")
                objects = set(bpy.data.objects) - before[0]
                faces = sum(
                    len(obj.data.polygons) for obj in objects if obj.type == "MESH"
                )
                opened.append(path)
                if faces == 0:
                    empty.append(path)
            except Exception as error:
                errors.append((path, str(error)))
            finally:
                for collection, original in zip(collections, before):
                    for item in set(collection) - original:
                        collection.remove(item, do_unlink=True)
    return opened, errors, empty


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if not args.directory.is_dir():
        parser.error(f"Not a directory: {args.directory}")
    src.register()
    try:
        opened, errors, empty = check_directory(args.directory)
    finally:
        src.unregister()
    print(f"\nOpened successfully ({len(opened)}):")
    for path in opened:
        print(f"  {path}")
    print(f"\nFailed ({len(errors)}):")
    for path, error in errors:
        print(f"  {path}: {error}")
    print(f"\nZero faces after import ({len(empty)}):")
    for path in empty:
        print(f"  {path}")
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())

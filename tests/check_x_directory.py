"""指定ディレクトリの .x を検査する / Check .x files in a directory.

Usage: python tests/check_x_directory.py DIRECTORY
"""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import os
from pathlib import Path
import sys
import sysconfig

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def initialize_worker():
    global bpy
    sys.path.insert(0, sysconfig.get_path("purelib"))
    import bpy
    import src

    src.register()


def check_file(path):
    collections = (
        bpy.data.objects,
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.images,
    )
    before = [set(collection) for collection in collections]
    try:
        result = getattr(bpy.ops, "import").directx_x_for_bve(
            filepath=str(path), remove_all=False
        )
        if result != {"FINISHED"}:
            raise RuntimeError(f"Import returned {result}")
        objects = set(bpy.data.objects) - before[0]
        faces = sum(len(obj.data.polygons) for obj in objects if obj.type == "MESH")
        return faces, None
    except Exception as error:
        return None, str(error)
    finally:
        for collection, original in zip(collections, before):
            for item in set(collection) - original:
                collection.remove(item, do_unlink=True)


def check_directory(directory, log_path):
    errors = []
    empty = []
    opened = []
    paths = []

    with open(log_path, "a", encoding="utf-8", buffering=1) as log:

        def record_error(path, error):
            path = Path(path).resolve()
            errors.append((path, str(error)))
            log.write(f"{path}: {error}\n")
            log.flush()

        def walk_error(error):
            record_error(error.filename, error)

        for root, dirs, files in os.walk(directory, onerror=walk_error):
            dirs.sort()
            paths.extend(
                (Path(root) / name).resolve()
                for name in sorted(files)
                if Path(name).suffix.lower() == ".x"
            )

        if paths:
            with ProcessPoolExecutor(
                max_workers=min(4, os.cpu_count() or 1), initializer=initialize_worker
            ) as pool:
                futures = {pool.submit(check_file, path): path for path in paths}
                for future in as_completed(futures):
                    path = futures[future]
                    try:
                        faces, error = future.result()
                    except Exception as exception:
                        record_error(path, exception)
                        continue
                    if error is not None:
                        record_error(path, error)
                    else:
                        opened.append(path)
                        if faces == 0:
                            empty.append(path)
    return sorted(opened), errors, sorted(empty)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if not args.directory.is_dir():
        parser.error(f"Not a directory: {args.directory}")
    log_path = Path("check_x_errors.log").resolve()
    opened, errors, empty = check_directory(args.directory, log_path)
    print(f"\nOpened successfully ({len(opened)}):")
    for path in opened:
        print(f"  {path}")
    print(f"\nFailed ({len(errors)}):")
    for path, error in errors:
        print(f"  {path}: {error}")
    print(f"\nError log: {log_path}")
    print(f"\nZero faces after import ({len(empty)}):")
    for path in empty:
        print(f"  {path}")
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())

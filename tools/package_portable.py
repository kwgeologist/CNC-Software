"""Create ordinary, independently extractable archives of the frozen app."""
import argparse
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from cnc_lathe import __version__


def package(bundle, release):
    app_folder = Path(f"CNC-Lathe-{__version__}")
    created = []
    with TemporaryDirectory() as temp:
        full_path = Path(temp)/"whole.zip"
        with ZipFile(full_path, "w", ZIP_DEFLATED, compresslevel=6) as full:
            for path in sorted(bundle.rglob("*")):
                if path.is_file():
                    full.write(path, app_folder/path.relative_to(bundle))
        with ZipFile(full_path) as full:
            bins = [[] for _ in range(8)]
            sizes = [0]*len(bins)
            entries = sorted(full.infolist(), key=lambda item: -item.compress_size)
            for item in entries:
                index = min(range(len(bins)), key=sizes.__getitem__)
                bins[index].append(item)
                sizes[index] += item.compress_size
            for number, items in enumerate(bins, 1):
                path = release/f"CNC-Lathe-v{__version__}-Windows-x64-Portable-part-{number}.zip"
                with ZipFile(path, "w", ZIP_DEFLATED, compresslevel=6) as part:
                    for item in items:
                        part.writestr(item.filename, full.read(item))
                    if number == 1:
                        part.writestr(str(app_folder/"Portable-readme.txt"),
                                      f"Extract all {len(bins)} ZIPs into the same destination.\r\n"
                                      f"Open {app_folder} and run CncLathe.exe.\r\n")
                with ZipFile(path) as part:
                    if part.testzip() is not None:
                        raise ValueError(f"Archive verification failed for {path}.")
                    for item in items:
                        if part.read(item.filename) != full.read(item):
                            raise ValueError(f"Unexpected data in {path}: {item.filename}.")
                if path.stat().st_size >= 10_000_000:
                    raise ValueError(f"{path.name} exceeds the split-download file size target.")
                created.append(path)
    manifest = release/"Portable-SHA256SUMS.txt"
    manifest.write_text("".join(f"{sha256(path.read_bytes()).hexdigest()}  {path.name}\n" for path in created))
    return created


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("release", type=Path)
    args = parser.parse_args()
    if not (args.bundle/"CncLathe.exe").is_file():
        parser.error("bundle must contain CncLathe.exe")
    args.release.mkdir(parents=True, exist_ok=True)
    for path in package(args.bundle, args.release):
        print(path)

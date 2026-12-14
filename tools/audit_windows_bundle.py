"""Read PE machine and certificate-directory fields for a Windows bundle."""
import argparse
import csv
from pathlib import Path
import struct


PE_SUFFIXES = {".exe", ".dll", ".pyd", ".ocx"}


def inspect_pe(path):
    with path.open("rb") as binary:
        if binary.read(2) != b"MZ":
            raise ValueError(f"Missing DOS header: {path}")
        binary.seek(0x3C)
        start, = struct.unpack("<I", binary.read(4))
        binary.seek(start)
        header = binary.read(24)
        if header[:4] != b"PE\0\0":
            raise ValueError(f"Missing PE header: {path}")
        machine, = struct.unpack_from("<H", header, 4)
        size, = struct.unpack_from("<H", header, 20)
        optional = binary.read(size)
        magic, = struct.unpack_from("<H", optional)
        table = {0x10b: 96, 0x20b: 112}[magic]
        cert_size = struct.unpack_from("<I", optional, table+8*4+4)[0] if size >= table+40 else 0
        return machine, cert_size


def audit(bundle, extras, report):
    install = [(str(p.relative_to(bundle)), p) for p in sorted(bundle.rglob("*"))
               if p.suffix.lower() in PE_SUFFIXES and p.is_file()]
    if not install or not (bundle/"CncLathe.exe").is_file():
        raise ValueError("The application directory does not contain a frozen Windows build.")
    with report.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("Binary", "PE machine", "Certificate table bytes"))
        for name, path in [*install, *((p.name, p) for p in extras)]:
            machine, cert = inspect_pe(path)
            writer.writerow((name, f"0x{machine:04x}", cert))
            if machine != 0x8664:
                raise ValueError(f"{name} has PE machine 0x{machine:04x}, expected AMD64.")
    return len(install)+len(extras)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("extras", type=Path, nargs="*")
    args = parser.parse_args()
    print(f"{audit(args.bundle, args.extras, args.report)} AMD64 PE images")

#!/usr/bin/env python3
"""
DWG -> DXF converter (AutoCAD COM or ODA File Converter CLI)
- Tries AutoCAD COM (Windows) first
- Falls back to ODA File Converter if available
- Works on single files or a whole folder (with --recurse)

Usage examples:
  python dwg_to_dxf.py "C:\path\file.dwg"
  python dwg_to_dxf.py "C:\path\folder" --out "C:\outDXF" --recurse
  python dwg_to_dxf.py "C:\path\file.dwg" --version 2013

Environment variable (optional):
  ODA_CONVERTER   path to ODAFileConverter executable
"""

import os
import sys
import time
import shutil
import argparse
from pathlib import Path
from typing import List, Optional, Tuple

# Optional Windows COM for AutoCAD
try:
    import win32com.client  # pywin32
    import pythoncom
except Exception:
    win32com = None  # not on Windows or pywin32 not installed


SUPPORTED_VERSIONS = {"2000", "2004", "2007", "2010", "2013", "2018", "2024"}  # common ODA versions


def is_windows() -> bool:
    return os.name == "nt"


def find_dwg_inputs(path: Path, recurse: bool) -> List[Path]:
    if path.is_file() and path.suffix.lower() == ".dwg":
        return [path]
    if path.is_dir():
        if recurse:
            return [p for p in path.rglob("*.dwg")]
        else:
            return [p for p in path.glob("*.dwg")]
    return []


# ----------------------- AutoCAD COM (Windows) -----------------------
def autocad_saveas_dxf(dwg: Path, dxf_out: Path, dxf_version: str = "2013", timeout_s: int = 90) -> bool:
    """
    Use AutoCAD COM to open a DWG and SAVEAS DXF (R2013, etc).
    Works on Windows with AutoCAD installed AND pywin32 available.
    """
    if not is_windows() or win32com is None:
        return False

    try:
        pythoncom.CoInitialize()
        acad = win32com.client.Dispatch("AutoCAD.Application")
        acad.Visible = False
        docs = acad.Documents
        doc = docs.Open(str(dwg.resolve()))

        # Use a command macro to force specific DXF version
        # Example: (command "._SAVEAS" "DXF" "C:/path/out.dxf" "2013")
        dxf_out.parent.mkdir(parents=True, exist_ok=True)
        macro = f'(command "._SAVEAS" "DXF" "{dxf_out.as_posix()}" "{dxf_version}") '
        doc.SendCommand(macro)

        # Wait for the file to appear
        t0 = time.time()
        while not dxf_out.exists() and time.time() - t0 < timeout_s:
            time.sleep(1)

        existed = dxf_out.exists()
        doc.Close(False)
        acad.Quit()
        return existed
    except Exception as e:
        # print debug and return False -> fallback to ODA if possible
        print(f"[AutoCAD COM] Failed for {dwg.name}: {e}")
        return False


# ----------------------- ODA File Converter CLI -----------------------
def find_oda_converter() -> Optional[Path]:
    """
    Try to locate ODAFileConverter executable.
    - Check ODA_CONVERTER env var first
    - Probe common install locations on Windows
    - Else rely on PATH (shutil.which)
    """
    env = os.getenv("ODA_CONVERTER")
    if env and Path(env).exists():
        return Path(env)

    # Windows typical locations (you can extend these)
    if is_windows():
        common_roots = [
            Path("C:/Program Files/ODA"),
            Path("C:/Program Files (x86)/ODA"),
            Path("C:/Program Files/Open Design Alliance"),
            Path("C:/Program Files (x86)/Open Design Alliance"),
        ]
        names = ["ODAFileConverter", "ODAFileConverter_x64", "ODAFileConverter.exe"]
        for root in common_roots:
            if root.exists():
                for exe in root.rglob("ODAFileConverter*.exe"):
                    return exe

    # PATH
    which = shutil.which("ODAFileConverter")
    if which:
        return Path(which)
    which = shutil.which("ODAFileConverter.exe")
    if which:
        return Path(which)

    return None


def oda_convert_batch(oda_exe: Path, inputs: List[Path], out_dir: Path, version: str) -> List[Tuple[Path, bool]]:
    """
    Convert using ODAFileConverter executable.
    ODA syntax (varies slightly across versions), typical:
      ODAFileConverter <in_dir> <out_dir> <from_ver> <to_fmt> <audit> <recurse>
    We’ll run one-by-one to keep it simple and predictable:
      ODAFileConverter <in_dir> <out_dir> ACAD<version> DXF 0 0
    """
    results = []
    out_dir.mkdir(parents=True, exist_ok=True)

    # The per-file approach: copy file to a temp dir, run converter on that dir
    tmp_root = out_dir / "_oda_tmp"
    tmp_root.mkdir(parents=True, exist_ok=True)

    try:
        for dwg in inputs:
            try:
                # Prepare a per-file temp dir
                tmp_dir = tmp_root / dwg.stem
                if tmp_dir.exists():
                    shutil.rmtree(tmp_dir, ignore_errors=True)
                tmp_dir.mkdir(parents=True, exist_ok=True)

                # Copy DWG into tmp dir
                tmp_dwg = tmp_dir / dwg.name
                shutil.copy2(dwg, tmp_dwg)

                # Run ODA on that folder
                # Example args: ODAFileConverter "in" "out" ACAD2013 DXF 0 0
                args = [
                    str(oda_exe),
                    str(tmp_dir),
                    str(out_dir),
                    f"ACAD{version}",
                    "DXF",
                    "0",  # audit off
                    "0",  # recurse off
                ]
                print(f"[ODA] Converting: {dwg.name} → DXF ({version})")
                ret = os.spawnv(os.P_WAIT, args[0], args)

                # Expect output DXF in out_dir with same base name
                out_dxf = out_dir / f"{dwg.stem}.dxf"
                ok = out_dxf.exists()
                results.append((out_dxf, ok))
                if not ok:
                    print(f"[ODA] Failed to create {out_dxf.name} (exit={ret})")
            except Exception as e:
                print(f"[ODA] Error on {dwg.name}: {e}")
                results.append((out_dir / f"{dwg.stem}.dxf", False))
    finally:
        # Clean up temp root
        try:
            shutil.rmtree(tmp_root, ignore_errors=True)
        except Exception:
            pass

    return results


# ----------------------- Orchestrator -----------------------
def convert_dwg_to_dxf(
    src: Path,
    out_dir: Path,
    version: str = "2013",
    recurse: bool = False
) -> int:
    """
    Returns number of successful conversions.
    """
    if version not in SUPPORTED_VERSIONS:
        print(f"⚠️ Unsupported DXF version '{version}'. Using 2013.")
        version = "2013"

    inputs = find_dwg_inputs(src, recurse)
    if not inputs:
        print("❌ No DWG files found.")
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    success = 0

    # Try AutoCAD COM on Windows (if available)
    use_autocad = is_windows() and win32com is not None

    # If ODA present, we may use it as fallback or primary if not Windows
    oda_exe = find_oda_converter()

    for dwg in inputs:
        out_dxf = out_dir / f"{dwg.stem}.dxf"

        ok = False
        if use_autocad:
            print(f"[AutoCAD COM] {dwg.name} → {out_dxf.name} ({version})")
            ok = autocad_saveas_dxf(dwg, out_dxf, version)
        if not ok and oda_exe is not None:
            # Fall back to ODA for this file (single-run path)
            results = oda_convert_batch(oda_exe, [dwg], out_dir, version)
            out_path, ok = results[0]
        if not ok:
            print(f"❌ Conversion failed: {dwg.name}")
        else:
            print(f"✅ Converted: {out_dxf.name}")
            success += 1

    print(f"\nDone. Converted {success}/{len(inputs)} file(s).")
    if success == 0:
        if not use_autocad:
            print("• AutoCAD COM not available (Windows + pywin32 + AutoCAD required).")
        if oda_exe is None:
            print("• ODA File Converter not found. Set ODA_CONVERTER env var to its executable, or install it.")
    return success


def main():
    ap = argparse.ArgumentParser(description="Convert DWG to DXF (AutoCAD COM or ODA File Converter)")
    ap.add_argument("input", help="DWG file or folder")
    ap.add_argument("--out", default=None, help="Output directory (default: alongside input for file, or <input>/DXF)")
    ap.add_argument("--version", default="2013", help="DXF target version (e.g., 2013, 2018)")
    ap.add_argument("--recurse", action="store_true", help="Search subfolders if input is a directory")
    args = ap.parse_args()

    src = Path(args.input).resolve()
    if not src.exists():
        print(f"❌ Not found: {src}")
        sys.exit(1)

    if args.out:
        out_dir = Path(args.out).resolve()
    else:
        out_dir = (src.parent if src.is_file() else src) / "DXF"

    count = convert_dwg_to_dxf(src, out_dir, version=args.version, recurse=args.recurse)
    sys.exit(0 if count > 0 else 2)


if __name__ == "__main__":
    main()

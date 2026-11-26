"""Build the Windows release (M9): icon, PyInstaller one-folder build, smoke test, portable zip,
installer scripts, and (when IExpress is available) a self-extracting Setup.exe.

  .venv/Scripts/python tools/build_release.py [--skip-setup] [--skip-smoke]

Output in release/:
  portable/FPSHockeyPro/FPSHockeyPro.exe     the game (no Python needed)
  FPSHockeyPro-Portable-<ver>.zip            unzip anywhere and run
  installer_stage/                           install.cmd / install.ps1 / uninstall.ps1 + the zip
  FPSHockeyPro-Setup-<ver>.exe               IExpress package that runs install.cmd
Saves always go to %LOCALAPPDATA%/FrontPageSportsHockeyPro/saves (src/paths.py), so reinstalling or
uninstalling never touches seasons and franchises. Nothing from the ROM study is included.
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
GAME = REPO / "game"
REL = REPO / "release"
APP = "FPSHockeyPro"
sys.path.insert(0, str(GAME / "src"))
from version import NAME, VERSION  # noqa: E402


# ----- icon -----------------------------------------------------------------------------------------------
def make_icon(dst_png, dst_ico):
    """Draw our icon (a puck crossing a stick on ice blue) and wrap PNGs in an .ico container."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import pygame
    pygame.init()
    pngs = []
    for size in (256, 64, 48, 32, 16):
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        k = size / 256
        pygame.draw.rect(s, (24, 92, 190), (0, 0, size, size), border_radius=int(48 * k))
        pygame.draw.rect(s, (233, 241, 248), (int(14 * k), int(14 * k), size - int(28 * k), size - int(28 * k)),
                         border_radius=int(38 * k))
        pygame.draw.line(s, (200, 30, 40), (int(14 * k), size // 2), (size - int(14 * k), size // 2), max(1, int(10 * k)))
        pygame.draw.line(s, (60, 40, 30), (int(60 * k), int(40 * k)), (int(170 * k), int(200 * k)), max(2, int(18 * k)))
        pygame.draw.line(s, (20, 20, 22), (int(170 * k), int(200 * k)), (int(215 * k), int(200 * k)), max(2, int(22 * k)))
        pygame.draw.ellipse(s, (12, 12, 14), (int(120 * k), int(150 * k), int(60 * k), int(30 * k)))
        path = dst_png.with_name(f"icon_{size}.png")
        pygame.image.save(s, str(path))
        pngs.append((size, path.read_bytes()))
        if size == 256:
            shutil.copy(path, dst_png)
    header = struct.pack("<HHH", 0, 1, len(pngs))
    offset = 6 + 16 * len(pngs)
    entries, blobs = b"", b""
    for size, data in pngs:
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset + len(blobs))
        blobs += data
    dst_ico.write_bytes(header + entries + blobs)


# ----- build ---------------------------------------------------------------------------------------------
def pyinstaller(ico):
    work = REL / "build"
    sep = ";" if os.name == "nt" else ":"
    cmd = [sys.executable, "-m", "PyInstaller", str(GAME / "src" / "main.py"), "--name", APP, "--noconfirm", "--clean",
           "--windowed", "--icon", str(ico), "--distpath", str(REL / "portable"), "--workpath", str(work),
           "--specpath", str(work), "--paths", str(GAME / "src"),
           "--add-data", f"{GAME / 'data'}{sep}data", "--add-data", f"{GAME / 'assets'}{sep}assets",
           "--hidden-import", "numpy", "--exclude-module", "tkinter", "--exclude-module", "pytest"]
    print(" ".join(cmd))
    subprocess.run(cmd, check=True)
    out = REL / "portable" / APP
    for doc in ("README.md", "RELEASE_NOTES.md"):
        src = GAME / doc if (GAME / doc).exists() else REPO / doc
        if src.exists():
            shutil.copy(src, out / doc)
    return out


def smoke(folder):
    """Run the built exe headless through a whole game and the menus; it must exit cleanly."""
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", HOCKEY_SAVES=str(REL / "smoke_saves"))
    r = subprocess.run([str(folder / f"{APP}.exe"), "--smoke", "6000", "--seed", "3"], env=env, timeout=900)
    print("smoke exit code", r.returncode)
    if r.returncode != 0:
        raise SystemExit("release smoke test failed")


def portable_zip(folder):
    z = REL / f"{APP}-Portable-{VERSION}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in folder.rglob("*"):
            zf.write(p, Path(APP) / p.relative_to(folder))
    print("wrote", z, f"{z.stat().st_size / 1e6:.1f} MB")
    return z


INSTALL_PS1 = r'''$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$dest = Join-Path $env:LOCALAPPDATA "Programs\{app}"
$zip = Get-ChildItem -Path $here -Filter "{app}-Portable-*.zip" | Select-Object -First 1
if (Test-Path $dest) {{ Remove-Item -Recurse -Force $dest }}
New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
Expand-Archive -Path $zip.FullName -DestinationPath (Split-Path $dest) -Force
$exe = Join-Path $dest "{app}.exe"
$shell = New-Object -ComObject WScript.Shell
foreach ($dir in @([Environment]::GetFolderPath("Desktop"), (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"))) {{
  $lnk = $shell.CreateShortcut((Join-Path $dir "{name}.lnk"))
  $lnk.TargetPath = $exe
  $lnk.WorkingDirectory = $dest
  $lnk.IconLocation = $exe
  $lnk.Save()
}}
Write-Host "Installed {name} {ver} to $dest"
'''

UNINSTALL_PS1 = r'''$dest = Join-Path $env:LOCALAPPDATA "Programs\{app}"
if (Test-Path $dest) {{ Remove-Item -Recurse -Force $dest }}
foreach ($dir in @([Environment]::GetFolderPath("Desktop"), (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"))) {{
  $lnk = Join-Path $dir "{name}.lnk"
  if (Test-Path $lnk) {{ Remove-Item $lnk }}
}}
Write-Host "Removed {name}. Your saves are kept in $env:LOCALAPPDATA\FrontPageSportsHockeyPro\saves"
'''


def stage_installer(zip_path):
    st = REL / "installer_stage"
    if st.exists():
        shutil.rmtree(st)
    st.mkdir(parents=True)
    shutil.copy(zip_path, st / zip_path.name)
    fmt = dict(app=APP, name=NAME, ver=VERSION)
    (st / "install.ps1").write_text(INSTALL_PS1.format(**fmt), encoding="utf-8")
    (st / "uninstall.ps1").write_text(UNINSTALL_PS1.format(**fmt), encoding="utf-8")
    (st / "install.cmd").write_text('@echo off\r\npowershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"\r\n',
                                    encoding="utf-8")
    return st


def setup_exe(stage):
    iexpress = Path(os.environ.get("WINDIR", "C:/Windows")) / "System32" / "iexpress.exe"
    if not iexpress.exists():
        print("IExpress not found: skipping Setup.exe (the portable zip and install.cmd still work)")
        return None
    target = REL / f"{APP}-Setup-{VERSION}.exe"
    files = [p.name for p in stage.iterdir()]
    sed = ["[Version]", "Class=IEXPRESS", "SEDVersion=3", "[Options]", "PackagePurpose=InstallApp", "ShowInstallProgramWindow=0",
           "HideExtractAnimation=1", "UseLongFileName=1", "InsideCompressed=0", "CAB_FixedSize=0", "CAB_ResvCodeSigning=0",
           "RebootMode=N", "InstallPrompt=", "DisplayLicense=", "FinishMessage=" + NAME + " is installed.",
           f"TargetName={target}", f"FriendlyName={NAME} {VERSION}", "AppLaunched=cmd /c install.cmd", "PostInstallCmd=<None>",
           "AdminQuietInstCmd=", "UserQuietInstCmd=", "SourceFiles=SourceFiles"]
    sed += ["[Strings]"] + [f"FILE{i}=\"{n}\"" for i, n in enumerate(files)]
    sed += ["[SourceFiles]", f"SourceFiles0={stage}\\", "[SourceFiles0]"] + [f"%FILE{i}%=" for i in range(len(files))]
    sed_path = REL / "setup.sed"
    sed_path.write_text("\r\n".join(sed) + "\r\n", encoding="ascii")
    subprocess.run([str(iexpress), "/N", "/Q", str(sed_path)], check=False, timeout=600)
    if target.exists():
        print("wrote", target, f"{target.stat().st_size / 1e6:.1f} MB")
        return target
    print("IExpress didn't produce a Setup.exe; use the portable zip / install.cmd")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-setup", action="store_true")
    ap.add_argument("--skip-smoke", action="store_true")
    a = ap.parse_args()
    REL.mkdir(exist_ok=True)
    (REL / "build").mkdir(exist_ok=True)
    ico = REL / "build" / "hockey.ico"
    make_icon(GAME / "assets" / "icon.png", ico)
    folder = pyinstaller(ico)
    if not a.skip_smoke:
        smoke(folder)
    z = portable_zip(folder)
    stage = stage_installer(z)
    if not a.skip_setup:
        setup_exe(stage)


if __name__ == "__main__":
    main()

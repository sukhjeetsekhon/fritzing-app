#!/usr/bin/env python3
"""
Cross-platform one-command bootstrap, build, package, and launch script for Fritzing.

Works on Windows 10/11 (MSVC), macOS (Xcode Clang), and Linux (GCC/Clang).
Populates the exact sibling directory layout expected by phoenix.pro so upstream
compatibility is preserved.
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

QT_VERSION_DEFAULT = "6.8.3"
BOOST_VERSION = "1.85.0"
BOOST_UNDERSCORE = "1_85_0"
LIBGIT2_VERSION = "1.7.1"
QUAZIP_VERSION = "1.4"
CLIPPER1_VERSION = "6.4.2"
NGSPICE_VERSION = "42"
SVGPP_VERSION = "1.3.1"
ZLIB_VERSION = "1.3.1"

REPO_ROOT = Path(__file__).resolve().parent.parent
DEPS_ROOT = REPO_ROOT.parent


def log(msg: str) -> None:
    print(f"[fritzing-easy-build] {msg}", flush=True)


def run(
    cmd: list[str] | str,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    shell: bool = False,
) -> None:
    display = cmd if isinstance(cmd, str) else " ".join(str(c) for c in cmd)
    log(f"Running: {display}")
    subprocess.run(cmd, cwd=cwd, env=env, shell=shell, check=True)


def download_file(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        log(f"Using cached download: {dest.name}")
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    log(f"Downloading {url} -> {dest.name}")
    req = urllib.request.Request(url, headers={"User-Agent": "fritzing-easy-build/1.0"})
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as f:
        shutil.copyfileobj(resp, f)
    tmp.replace(dest)
    return dest


def extract_archive(archive: Path, dest_dir: Path) -> None:
    log(f"Extracting {archive.name} -> {dest_dir}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = archive.name.lower()
    if name.endswith(".zip"):
        with zipfile.ZipFile(archive, "r") as zf:
            zf.extractall(dest_dir)
    elif name.endswith((".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")):
        with tarfile.open(archive, "r:*") as tf:
            tf.extractall(dest_dir)
    else:
        raise RuntimeError(f"Unsupported archive format: {archive}")


def detect_platform() -> tuple[str, str]:
    sys_name = platform.system().lower()
    machine = platform.machine().lower()
    if sys_name == "windows":
        os_key = "windows"
    elif sys_name == "darwin":
        os_key = "macos"
    elif sys_name == "linux":
        os_key = "linux"
    else:
        raise RuntimeError(f"Unsupported OS: {platform.system()}")

    if machine in ("amd64", "x86_64", "x64"):
        arch = "x64"
    elif machine in ("arm64", "aarch64"):
        arch = "arm64"
    else:
        arch = machine
    return os_key, arch


def find_vs_vcvars64() -> Path:
    vswhere = Path(
        r"C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe"
    )
    if vswhere.exists():
        out = subprocess.check_output(
            [
                str(vswhere),
                "-latest",
                "-products",
                "*",
                "-requires",
                "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                "-property",
                "installationPath",
            ],
            text=True,
        ).strip()
        if out:
            vcvars = Path(out) / "VC" / "Auxiliary" / "Build" / "vcvars64.bat"
            if vcvars.exists():
                return vcvars
    for year in ("2022", "2019"):
        for edition in ("Enterprise", "Professional", "Community", "BuildTools"):
            candidate = (
                Path(rf"C:\Program Files\Microsoft Visual Studio\{year}\{edition}")
                / "VC"
                / "Auxiliary"
                / "Build"
                / "vcvars64.bat"
            )
            if candidate.exists():
                return candidate
    raise RuntimeError(
        "Visual Studio C++ x64 build tools (vcvars64.bat) not found. "
        "Install Visual Studio 2022 (Desktop development with C++)."
    )


def get_msvc_env() -> dict[str, str]:
    vcvars = find_vs_vcvars64()
    log(f"Loading MSVC environment from {vcvars}")
    cmd = f'"{vcvars}" >nul && set'
    out = subprocess.check_output(cmd, shell=True, text=True)
    env = os.environ.copy()
    for line in out.splitlines():
        if "=" in line:
            k, _, v = line.partition("=")
            env[k] = v
    return env


def ensure_aqt() -> Path:
    venv_dir = DEPS_ROOT / ".fritzing-build-venv"
    if platform.system().lower() == "windows":
        py = venv_dir / "Scripts" / "python.exe"
        aqt_exe = venv_dir / "Scripts" / "aqt.exe"
    else:
        py = venv_dir / "bin" / "python"
        aqt_exe = venv_dir / "bin" / "aqt"

    if not py.exists():
        log(f"Creating build virtualenv at {venv_dir}")
        run([sys.executable, "-m", "venv", str(venv_dir)])
        run([str(py), "-m", "pip", "install", "--upgrade", "pip"])

    if not aqt_exe.exists():
        run([str(py), "-m", "pip", "install", "aqtinstall"])
    return aqt_exe


def ensure_qt(os_key: str, arch: str, qt_version: str) -> tuple[Path, Path | None]:
    """Install Qt 6 via aqtinstall into ../qt if not already present. Returns (qt_prefix, jom_exe)."""
    env_qt = os.environ.get("QT_ROOT_DIR") or os.environ.get("Qt6_DIR")
    qt_base = DEPS_ROOT / "qt"

    qt_ver_tuple = tuple(int(p) for p in qt_version.split(".")[:2])
    if os_key == "windows":
        if qt_ver_tuple >= (6, 8):
            target_arch = "win64_msvc2022_64"
            qt_subdir = "msvc2022_64"
        else:
            target_arch = "win64_msvc2019_64"
            qt_subdir = "msvc2019_64"
        aqt_host = "windows"
    elif os_key == "macos":
        target_arch = "clang_64"
        qt_subdir = "macos"
        aqt_host = "mac"
    else:
        target_arch = "linux_gcc_64" if qt_ver_tuple >= (6, 7) else "gcc_64"
        qt_subdir = "gcc_64"
        aqt_host = "linux"

    qt_prefix = Path(env_qt) if env_qt else (qt_base / qt_version / qt_subdir)
    qmake_name = "qmake.exe" if os_key == "windows" else "qmake"
    ver_dir = qt_base / qt_version
    if not (qt_prefix / "bin" / qmake_name).exists() and ver_dir.exists():
        found = list(ver_dir.glob(f"*/bin/{qmake_name}"))
        if found:
            qt_prefix = found[0].parent.parent

    has_qmake = (qt_prefix / "bin" / qmake_name).exists()
    has_5compat = (qt_prefix / "lib" / "cmake" / "Qt6Core5Compat" / "Qt6Core5CompatConfig.cmake").exists()
    if not (has_qmake and has_5compat):
        aqt_exe = ensure_aqt()
        qt_base.mkdir(parents=True, exist_ok=True)
        run(
            [
                str(aqt_exe),
                "install-qt",
                aqt_host,
                "desktop",
                qt_version,
                target_arch,
                "-m",
                "qtserialport",
                "qt5compat",
                "-O",
                str(qt_base),
            ]
        )
        if not (qt_prefix / "bin" / qmake_name).exists() and ver_dir.exists():
            found = list(ver_dir.glob(f"*/bin/{qmake_name}"))
            if found:
                qt_prefix = found[0].parent.parent
    else:
        log(f"Using existing Qt at {qt_prefix}")

    jom_exe: Path | None = None
    if os_key == "windows":
        jom_candidates = list((qt_base / "Tools").glob("**/jom.exe")) if (qt_base / "Tools").exists() else []
        if not jom_candidates:
            jom_dir = qt_base / "Tools" / "jom"
            jom_zip = DEPS_ROOT / ".fritzing-downloads" / "jom.zip"
            try:
                download_file("https://download.qt.io/official_releases/jom/jom.zip", jom_zip)
                extract_archive(jom_zip, jom_dir)
            except Exception:
                pass
            jom_candidates = list((qt_base / "Tools").glob("**/jom.exe")) if (qt_base / "Tools").exists() else []
        if jom_candidates:
            jom_exe = jom_candidates[0]
            log(f"Found jom: {jom_exe}")

    return qt_prefix, jom_exe


def ensure_zlib(downloads: Path, os_key: str, env: dict[str, str]) -> Path | None:
    if os_key != "windows":
        return None
    zlib_dir = DEPS_ROOT / f"zlib-{ZLIB_VERSION}"
    if (zlib_dir / "lib" / "zlibstatic.lib").exists():
        log(f"Using existing zlib at {zlib_dir}")
        return zlib_dir

    src_tmp = DEPS_ROOT / ".build-src" / f"zlib-{ZLIB_VERSION}"
    if not (src_tmp / "CMakeLists.txt").exists():
        archive = download_file(
            f"https://github.com/madler/zlib/releases/download/v{ZLIB_VERSION}/zlib-{ZLIB_VERSION}.tar.gz",
            downloads / f"zlib-{ZLIB_VERSION}.tar.gz",
        )
        extract_archive(archive, DEPS_ROOT / ".build-src")

    build_tmp = src_tmp / "build"
    if build_tmp.exists():
        shutil.rmtree(build_tmp)
    build_tmp.mkdir(parents=True)

    run(
        [
            "cmake",
            str(src_tmp),
            "-B",
            str(build_tmp),
            f"-DCMAKE_INSTALL_PREFIX={zlib_dir}",
            "-DCMAKE_BUILD_TYPE=Release",
            "-DZLIB_BUILD_EXAMPLES=OFF",
            "-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
        ],
        env=env,
    )
    run(["cmake", "--build", str(build_tmp), "--config", "Release", "--parallel"], env=env)
    run(["cmake", "--install", str(build_tmp), "--config", "Release"], env=env)
    return zlib_dir


def ensure_boost(downloads: Path) -> None:
    boost_dir = DEPS_ROOT / f"boost_{BOOST_UNDERSCORE}"
    if (boost_dir / "boost" / "version.hpp").exists():
        log(f"Using existing Boost at {boost_dir}")
        return
    archive = download_file(
        f"https://archives.boost.io/release/{BOOST_VERSION}/source/boost_{BOOST_UNDERSCORE}.tar.gz",
        downloads / f"boost_{BOOST_UNDERSCORE}.tar.gz",
    )
    extract_archive(archive, DEPS_ROOT)
    if not (boost_dir / "boost" / "version.hpp").exists():
        raise RuntimeError(f"Boost headers not found after extraction at {boost_dir}")


def ensure_svgpp(downloads: Path) -> None:
    svgpp_dir = DEPS_ROOT / f"svgpp-{SVGPP_VERSION}"
    if (svgpp_dir / "include" / "svgpp" / "svgpp.hpp").exists():
        log(f"Using existing svgpp at {svgpp_dir}")
        return
    archive = download_file(
        f"https://github.com/svgpp/svgpp/archive/refs/tags/v{SVGPP_VERSION}.tar.gz",
        downloads / f"svgpp-{SVGPP_VERSION}.tar.gz",
    )
    extract_archive(archive, DEPS_ROOT)
    if not (svgpp_dir / "include" / "svgpp" / "svgpp.hpp").exists():
        raise RuntimeError(f"svgpp headers not found at {svgpp_dir}")


def ensure_clipper1(downloads: Path, os_key: str, env: dict[str, str]) -> None:
    clipper_dir = DEPS_ROOT / f"Clipper1-{CLIPPER1_VERSION}"
    lib_exists = any((clipper_dir / "lib").glob("*polyclipping*")) if (clipper_dir / "lib").exists() else False
    if (clipper_dir / "include" / "polyclipping" / "clipper.hpp").exists() and lib_exists:
        log(f"Using existing Clipper1 at {clipper_dir}")
        return

    src_tmp = DEPS_ROOT / ".build-src" / f"clipper-{CLIPPER1_VERSION}"
    if not (src_tmp / "cpp" / "CMakeLists.txt").exists():
        archive = download_file(
            f"https://sourceforge.net/projects/polyclipping/files/clipper_ver{CLIPPER1_VERSION}.zip/download",
            downloads / f"clipper_ver{CLIPPER1_VERSION}.zip",
        )
        extract_archive(archive, src_tmp)

    build_tmp = src_tmp / "build"
    if build_tmp.exists():
        shutil.rmtree(build_tmp)
    build_tmp.mkdir(parents=True)

    cmake_args = [
        "cmake",
        str(src_tmp / "cpp"),
        "-B",
        str(build_tmp),
        f"-DCMAKE_INSTALL_PREFIX={clipper_dir}",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DBUILD_SHARED_LIBS=OFF",
        "-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
    ]
    run(cmake_args, env=env)
    run(["cmake", "--build", str(build_tmp), "--config", "Release", "--parallel"], env=env)
    run(["cmake", "--install", str(build_tmp), "--config", "Release"], env=env)


def ensure_libgit2(
    downloads: Path, os_key: str, zlib_dir: Path | None, env: dict[str, str]
) -> None:
    libgit_dir = DEPS_ROOT / f"libgit2-{LIBGIT2_VERSION}"
    lib_name = "git2.lib" if os_key == "windows" else ("libgit2.a" if os_key == "macos" else "libgit2.so")
    if (libgit_dir / "include" / "git2.h").exists() and (libgit_dir / "lib" / lib_name).exists():
        log(f"Using existing libgit2 at {libgit_dir}")
        return

    src_tmp = DEPS_ROOT / ".build-src" / f"libgit2-{LIBGIT2_VERSION}"
    if not (src_tmp / "CMakeLists.txt").exists():
        archive = download_file(
            f"https://github.com/libgit2/libgit2/archive/refs/tags/v{LIBGIT2_VERSION}.tar.gz",
            downloads / f"libgit2-{LIBGIT2_VERSION}.tar.gz",
        )
        extract_archive(archive, DEPS_ROOT / ".build-src")

    build_tmp = src_tmp / "build"
    if build_tmp.exists():
        shutil.rmtree(build_tmp)
    build_tmp.mkdir(parents=True)

    shared = "ON" if os_key == "linux" else "OFF"
    cmake_args = [
        "cmake",
        str(src_tmp),
        "-B",
        str(build_tmp),
        f"-DCMAKE_INSTALL_PREFIX={libgit_dir}",
        "-DCMAKE_BUILD_TYPE=Release",
        f"-DBUILD_SHARED_LIBS={shared}",
        "-DBUILD_TESTS=OFF",
        "-DBUILD_CLI=OFF",
        "-DUSE_SSH=OFF",
    ]
    if os_key == "windows":
        cmake_args.append("-DUSE_HTTPS=WinHTTP")
        if zlib_dir:
            cmake_args.extend([
                f"-DZLIB_INCLUDE_DIR={zlib_dir / 'include'}",
                f"-DZLIB_LIBRARY={zlib_dir / 'lib' / 'zlibstatic.lib'}",
            ])
    run(cmake_args, env=env)
    run(["cmake", "--build", str(build_tmp), "--config", "Release", "--parallel"], env=env)
    run(["cmake", "--install", str(build_tmp), "--config", "Release"], env=env)


def ensure_quazip(
    downloads: Path,
    os_key: str,
    qt_version: str,
    qt_prefix: Path,
    zlib_dir: Path | None,
    env: dict[str, str],
) -> None:
    quazip_dir = DEPS_ROOT / f"quazip-{qt_version}-{QUAZIP_VERSION}"
    lib_exists = any((quazip_dir / "lib").glob("*quazip1-qt6*")) if (quazip_dir / "lib").exists() else False
    if (quazip_dir / "include" / f"QuaZip-Qt6-{QUAZIP_VERSION}").exists() and lib_exists:
        log(f"Using existing QuaZip at {quazip_dir}")
        return

    src_tmp = DEPS_ROOT / ".build-src" / f"quazip-{QUAZIP_VERSION}"
    if not (src_tmp / "CMakeLists.txt").exists():
        archive = download_file(
            f"https://github.com/stachenov/quazip/archive/refs/tags/v{QUAZIP_VERSION}.tar.gz",
            downloads / f"quazip-{QUAZIP_VERSION}.tar.gz",
        )
        extract_archive(archive, DEPS_ROOT / ".build-src")

    build_tmp = src_tmp / "build"
    if build_tmp.exists():
        shutil.rmtree(build_tmp)
    build_tmp.mkdir(parents=True)

    cmake_args = [
        "cmake",
        str(src_tmp),
        "-B",
        str(build_tmp),
        f"-DCMAKE_INSTALL_PREFIX={quazip_dir}",
        f"-DCMAKE_PREFIX_PATH={qt_prefix}",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DQUAZIP_QT_MAJOR_VERSION=6",
        "-DBUILD_SHARED_LIBS=OFF",
        "-DQUAZIP_BZIP2=OFF",
    ]
    if os_key == "windows" and zlib_dir:
        cmake_args.extend([
            f"-DZLIB_INCLUDE_DIR={zlib_dir / 'include'}",
            f"-DZLIB_LIBRARY={zlib_dir / 'lib' / 'zlibstatic.lib'}",
        ])
    run(cmake_args, env=env)
    run(["cmake", "--build", str(build_tmp), "--config", "Release", "--parallel"], env=env)
    run(["cmake", "--install", str(build_tmp), "--config", "Release"], env=env)


def ensure_ngspice(downloads: Path, os_key: str) -> None:
    ngspice_dir = DEPS_ROOT / f"ngspice-{NGSPICE_VERSION}"
    target_hdr = ngspice_dir / "include" / "ngspice" / "sharedspice.h"
    if not target_hdr.exists():
        if not (ngspice_dir / "src" / "include" / "ngspice" / "sharedspice.h").exists():
            archive = download_file(
                f"https://sourceforge.net/projects/ngspice/files/ng-spice-rework/old-releases/{NGSPICE_VERSION}/ngspice-{NGSPICE_VERSION}.tar.gz/download",
                downloads / f"ngspice-{NGSPICE_VERSION}.tar.gz",
            )
            extract_archive(archive, DEPS_ROOT)
        src_inc = ngspice_dir / "src" / "include"
        if src_inc.exists() and not (ngspice_dir / "include").exists():
            shutil.copytree(src_inc, ngspice_dir / "include")
        if not target_hdr.exists():
            raise RuntimeError(f"ngspice headers not found at {ngspice_dir}")
    else:
        log(f"Using existing ngspice at {ngspice_dir}")

    if os_key == "windows" and not (ngspice_dir / "bin" / "ngspice.dll").exists():
        try:
            dll_zip = download_file(
                f"https://sourceforge.net/projects/ngspice/files/ng-spice-rework/old-releases/{NGSPICE_VERSION}/ngspice-{NGSPICE_VERSION}_dll_64.7z/download",
                downloads / f"ngspice-{NGSPICE_VERSION}_dll_64.7z",
            )
            dll_tmp = DEPS_ROOT / ".build-src" / "ngspice-dll"
            aqt_exe = ensure_aqt()
            py_venv = aqt_exe.parent / ("python.exe" if os_key == "windows" else "python")
            run(
                [
                    str(py_venv),
                    "-c",
                    f"import py7zr; py7zr.SevenZipFile(r'{dll_zip}', mode='r').extractall(path=r'{dll_tmp}')",
                ]
            )
            dlls = list(dll_tmp.glob("**/ngspice.dll"))
            if dlls:
                (ngspice_dir / "bin").mkdir(parents=True, exist_ok=True)
                shutil.copy2(dlls[0], ngspice_dir / "bin" / "ngspice.dll")
        except Exception as exc:
            log(f"Warning: could not fetch prebuilt ngspice.dll ({exc}); simulation will be unavailable unless ngspice.dll is provided.")


def ensure_parts() -> Path:
    parts_dir = REPO_ROOT / "parts"
    if (parts_dir / "core").exists():
        log(f"Using existing parts at {parts_dir}")
        return parts_dir

    sibling_parts = DEPS_ROOT / "fritzing-parts"
    if not (sibling_parts / "core").exists():
        log("Cloning fritzing-parts (shallow clone)...")
        run(
            [
                "git",
                "clone",
                "--depth",
                "1",
                "https://github.com/fritzing/fritzing-parts.git",
                str(sibling_parts),
            ]
        )

    if not parts_dir.exists():
        try:
            os.symlink(sibling_parts, parts_dir, target_is_directory=True)
        except OSError:
            shutil.copytree(sibling_parts, parts_dir)
    return parts_dir


def build_fritzing(
    os_key: str,
    qt_prefix: Path,
    jom_exe: Path | None,
    zlib_dir: Path | None,
    env: dict[str, str],
    verbose: bool = False,
) -> Path:
    qmake = qt_prefix / "bin" / ("qmake.exe" if os_key == "windows" else "qmake")
    qmake_args = [
        str(qmake),
        str(REPO_ROOT / "phoenix.pro"),
        "CONFIG+=release",
        "QT+=core5compat",
    ]
    if not verbose:
        warn_flag = "/W0" if os_key == "windows" else "-w"
        qmake_args.extend([f"QMAKE_CXXFLAGS+={warn_flag}", f"QMAKE_CFLAGS+={warn_flag}"])
    if os_key == "windows":
        qmake_args.append("QMAKE_TARGET.arch=x86_64")
        win_libs = [
            "-ladvapi32",
            "-lcrypt32",
            "-lole32",
            "-lrpcrt4",
            "-lwinhttp",
            "-lsecur32",
            "-lws2_32",
        ]
        if zlib_dir:
            zlib_lib = str(zlib_dir / "lib").replace("\\", "/")
            win_libs.insert(0, f"-L{zlib_lib}")
            win_libs.insert(1, "-lzlibstatic")
        qmake_args.append(f"LIBS+={' '.join(win_libs)}")

    run(qmake_args, cwd=REPO_ROOT, env=env)

    if os_key == "windows":
        make_tool = str(jom_exe) if jom_exe else "nmake"
        run([make_tool, "release"], cwd=REPO_ROOT, env=env)
        exe = DEPS_ROOT / "release64" / "Fritzing.exe"
    elif os_key == "macos":
        cpus = str(os.cpu_count() or 4)
        run(["make", f"-j{cpus}"], cwd=REPO_ROOT, env=env)
        exe = DEPS_ROOT / "release64" / "Fritzing.app"
    else:
        cpus = str(os.cpu_count() or 4)
        run(["make", f"-j{cpus}"], cwd=REPO_ROOT, env=env)
        exe = REPO_ROOT / "Fritzing"
        if not exe.exists():
            alt = DEPS_ROOT / "release64" / "Fritzing"
            if alt.exists():
                exe = alt

    if not exe.exists():
        raise RuntimeError(f"Expected built binary not found at {exe}")
    log(f"Built Fritzing: {exe}")
    return exe


def package_fritzing(
    os_key: str,
    qt_prefix: Path,
    built_target: Path,
    parts_dir: Path,
    output_dir: Path,
    env: dict[str, str],
) -> Path:
    deploy_dir = output_dir / "Fritzing"
    if deploy_dir.exists():
        shutil.rmtree(deploy_dir)
    deploy_dir.mkdir(parents=True, exist_ok=True)

    if os_key == "macos":
        app_dest = deploy_dir / "Fritzing.app"
        shutil.copytree(built_target, app_dest, symlinks=True)
        macdeployqt = qt_prefix / "bin" / "macdeployqt"
        run([str(macdeployqt), str(app_dest)], env=env)
        res_dir = app_dest / "Contents" / "MacOS"
    elif os_key == "windows":
        exe_dest = deploy_dir / "Fritzing.exe"
        shutil.copy2(built_target, exe_dest)
        windeployqt = qt_prefix / "bin" / "windeployqt.exe"
        run([str(windeployqt), "--release", "--no-translations", str(exe_dest)], env=env)
        ngspice_dll = DEPS_ROOT / f"ngspice-{NGSPICE_VERSION}" / "bin" / "ngspice.dll"
        if ngspice_dll.exists():
            shutil.copy2(ngspice_dll, deploy_dir / "ngspice.dll")
        res_dir = deploy_dir
    else:
        exe_bin = deploy_dir / "Fritzing.bin"
        shutil.copy2(built_target, exe_bin)
        os.chmod(exe_bin, 0o755)
        launcher = deploy_dir / "Fritzing"
        launcher.write_text(
            "#!/bin/sh\n"
            'HERE="$(cd "$(dirname "$0")" && pwd)"\n'
            'export LD_LIBRARY_PATH="$HERE/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"\n'
            'export QT_PLUGIN_PATH="$HERE/plugins${QT_PLUGIN_PATH:+:$QT_PLUGIN_PATH}"\n'
            'exec "$HERE/Fritzing.bin" "$@"\n',
            encoding="utf-8",
        )
        os.chmod(launcher, 0o755)
        lib_dest = deploy_dir / "lib"
        lib_dest.mkdir(exist_ok=True)
        for lib_dir in (
            qt_prefix / "lib",
            DEPS_ROOT / f"libgit2-{LIBGIT2_VERSION}" / "lib",
        ):
            if lib_dir.exists():
                for so in lib_dir.glob("*.so*"):
                    if so.is_file() or so.is_symlink():
                        target = lib_dest / so.name
                        if not target.exists():
                            shutil.copy2(so, target)
        plugins_dest = deploy_dir / "plugins"
        for pdir in ("platforms", "sqldrivers", "imageformats", "printsupport", "iconengines", "tls"):
            src_p = qt_prefix / "plugins" / pdir
            if src_p.exists():
                shutil.copytree(src_p, plugins_dest / pdir, dirs_exist_ok=True)
        (deploy_dir / "qt.conf").write_text("[Paths]\nPlugins = plugins\nLibraries = lib\n", encoding="utf-8")
        res_dir = deploy_dir

    # Copy runtime assets
    for asset in ("translations", "sketches", "help"):
        src_a = REPO_ROOT / asset
        if src_a.exists():
            shutil.copytree(src_a, res_dir / asset, dirs_exist_ok=True)

    for doc in ("README.md", "INSTALL.txt", "LICENSE.GPL2", "LICENSE.GPL3", "LICENSE.CC-BY-SA"):
        src_d = REPO_ROOT / doc
        if src_d.exists():
            shutil.copy2(src_d, res_dir / doc)

    # Copy fritzing-parts (keep .git so Fritzing's parts-update checker finds the git repo)
    parts_dest = res_dir / "fritzing-parts"
    shutil.copytree(
        parts_dir,
        parts_dest,
        ignore=shutil.ignore_patterns(".github"),
        dirs_exist_ok=True,
    )

    # Pre-generate parts.db
    bin_path = (res_dir / "Fritzing") if os_key != "windows" else (res_dir / "Fritzing.exe")
    db_cmd = [str(bin_path), "-pp", str(parts_dest), "-db", str(parts_dest / "parts.db")]
    if os_key == "linux":
        run_env = env.copy()
        run_env["QT_QPA_PLATFORM"] = "offscreen"
        run(db_cmd, env=run_env)
    else:
        run(db_cmd, env=env)

    log(f"Packaged portable Fritzing at {deploy_dir}")
    return deploy_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Easy cross-platform build & run for Fritzing")
    parser.add_argument("--qt-version", default=QT_VERSION_DEFAULT, help="Qt 6 version (default: 6.5.3)")
    parser.add_argument("--output-dir", default=str(REPO_ROOT / "dist"), help="Packaged output directory")
    parser.add_argument("--skip-package", action="store_true", help="Build only, skip portable packaging")
    parser.add_argument("--run", action="store_true", help="Launch Fritzing after build/package")
    parser.add_argument("--verbose", action="store_true", help="Show compiler warnings during build")
    args = parser.parse_args()

    os_key, arch = detect_platform()
    log(f"Detected platform: {os_key} ({arch})")

    env = get_msvc_env() if os_key == "windows" else os.environ.copy()
    downloads = DEPS_ROOT / ".fritzing-downloads"

    qt_prefix, jom_exe = ensure_qt(os_key, arch, args.qt_version)
    env["PATH"] = str(qt_prefix / "bin") + os.pathsep + env.get("PATH", "")

    zlib_dir = ensure_zlib(downloads, os_key, env)
    ensure_boost(downloads)
    ensure_svgpp(downloads)
    ensure_clipper1(downloads, os_key, env)
    ensure_libgit2(downloads, os_key, zlib_dir, env)
    ensure_quazip(downloads, os_key, args.qt_version, qt_prefix, zlib_dir, env)
    ensure_ngspice(downloads, os_key)
    parts_dir = ensure_parts()

    built = build_fritzing(os_key, qt_prefix, jom_exe, zlib_dir, env, verbose=args.verbose)

    launch_bin = built
    if not args.skip_package:
        deploy_dir = package_fritzing(
            os_key, qt_prefix, built, parts_dir, Path(args.output_dir), env
        )
        if os_key == "windows":
            launch_bin = deploy_dir / "Fritzing.exe"
        elif os_key == "macos":
            launch_bin = deploy_dir / "Fritzing.app" / "Contents" / "MacOS" / "Fritzing"
        else:
            launch_bin = deploy_dir / "Fritzing"

    if args.run:
        log(f"Launching Fritzing: {launch_bin}")
        if os_key == "macos" and launch_bin.suffix == ".app":
            subprocess.Popen(["open", str(launch_bin)])
        else:
            subprocess.Popen([str(launch_bin)])

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Fritzing

|Branch|Badge|
|------|-----|
|master|[![Build Status](https://travis-ci.org/fritzing/fritzing-app.svg?branch=master)](https://travis-ci.org/fritzing/fritzing-app)|
|develop|[![Build Status](https://travis-ci.org/fritzing/fritzing-app.svg?branch=develop)](https://travis-ci.org/fritzing/fritzing-app)|

The Fritzing application is an Electronic Design Automation software with a low entry barrier, suited for the needs of makers and hobbyists. It offers a unique real-life "breadboard" view, and a parts library with many commonly used high-level components. Fritzing makes it very easy to communicate about circuits, as well as to turn them into PCB layouts ready for production. It is particularly popular among Arduino and Raspberry Pi users, and is widely used in education and creative tinkering.

* For more information on Fritzing and its related activities, visit [http://fritzing.org](http://fritzing.org). There you can also [download](http://fritzing.org/download) the latest releases for all platforms and get help on getting started.

* To report a problem or suggest improvements, use the [issue tracker](https://github.com/fritzing/fritzing-app/issues) or the [user forum](http://forum.fritzing.org).
Please provide steps, what operating system you are on, including the version. Add screenshots or copies of error messages, describe what behavior you saw and what you expected.

* If you would like to help with the development, please take a look at those labels:
  * [![label: easy start][~easy start]](https://github.com/fritzing/fritzing-app/labels/easy%20start)
  * [![label: challenging start][~challenging start]](https://github.com/fritzing/fritzing-app/labels/challenging%20start)

Some of those don't need C++ skills, like reproducing an issue on a certain platform, or verifying translations of languages we don't speak. If there is something for you, you might want to check the [developer instructions](https://github.com/fritzing/fritzing-app/wiki) next. This includes information about how to compile and run the Fritzing app.

## Quick Start: Easy Build & Run

This fork includes a one-command cross-platform setup (`tools/easy_build.py`) and automated GitHub Actions builds so anyone can run Fritzing without manually hunting down and configuring Qt and its C++ dependencies.

### Option 1: One-Line Auto-Installer (Recommended — No Compiling Required)

Every push to `main` or `develop` automatically builds ready-to-run portable packages for **Windows**, **macOS**, and **Linux** and publishes them under **Releases** (`latest` rolling pre-release) in this repository.

The auto-installer scripts detect your OS and architecture, download the newest release, extract it to a user-level folder (no admin/sudo required), create Desktop & Start Menu / Applications shortcuts, and launch Fritzing.

#### Windows 10/11 (PowerShell)
```powershell
irm https://raw.githubusercontent.com/sukhjeetsekhon/fritzing-app/develop/install_fritzing.ps1 | iex
```
Installs to `%LOCALAPPDATA%\Fritzing` and creates Desktop & Start Menu shortcuts. You can also download [install_fritzing.ps1](install_fritzing.ps1) and pass `-Version <tag>` or `-NoLaunch`.

#### macOS & Linux (Terminal)
```bash
curl -fsSL https://raw.githubusercontent.com/sukhjeetsekhon/fritzing-app/develop/install_fritzing.sh | bash
```
* **macOS**: Installs `Fritzing.app` into `/Applications` (or `~/Applications`), removes Gatekeeper quarantine, and adds a Desktop shortcut.
* **Linux**: Installs into `~/.local/share/Fritzing` and creates `.desktop` shortcuts in `~/.local/share/applications` and `~/Desktop`.
* Pass `--version <tag>` or `--no-launch` via `bash -s -- --version <tag>` if desired.

#### Manual Download
You can also download the archive directly from **Releases** (`Fritzing-windows-x64.zip`, `Fritzing-macos.zip`, or `Fritzing-linux-x64.tar.gz`), extract it, and run `Fritzing.exe` (Windows), `Fritzing.app` (macOS), or `./Fritzing` (Linux).

### Option 2: Build & Run from Source in One Command

> **Note:** Fritzing's build file (`phoenix.pro`) expects its dependencies (`qt`, `boost`, `libgit2`, `quazip`, `Clipper1`, `ngspice`, `svgpp`, `zlib`, `fritzing-parts`) as **sibling folders in `../`**. To avoid cluttering your parent directory, put `fritzing-app` inside its own dedicated folder first:

```bash
mkdir fritzing-workspace && cd fritzing-workspace
git clone https://github.com/sukhjeetsekhon/fritzing-app.git
cd fritzing-app
```

Then run the launcher for your operating system. On the first run, it automatically downloads Qt 6.5.3, builds all required C++ dependencies (`boost`, `libgit2`, `quazip`, `Clipper1`, `ngspice`, `svgpp`, `zlib`) in sibling directories, clones `fritzing-parts`, compiles Fritzing, packages a portable build into `dist/Fritzing/`, and launches the app. Subsequent runs reuse cached dependencies and finish quickly.

#### Windows 10/11
**Prerequisites:** [Visual Studio 2022](https://visualstudio.microsoft.com/) (with the *Desktop development with C++* workload), [Python 3.10+](https://www.python.org/downloads/), [CMake](https://cmake.org/download/), and [Git](https://git-scm.com/).

```bat
run_fritzing.bat
```

#### macOS
**Prerequisites:** Xcode Command Line Tools (`xcode-select --install`), Python 3.10+, CMake, and Git.

```bash
chmod +x run_fritzing.sh
./run_fritzing.sh
```

#### Linux (Ubuntu / Debian)
**Prerequisites:**
```bash
sudo apt-get update && sudo apt-get install -y \
  build-essential cmake pkg-config git python3 python3-venv \
  libgl1-mesa-dev libxkbcommon-dev libxkbcommon-x11-dev \
  libssl-dev zlib1g-dev \
  libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
  libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-xfixes0 \
  libxcb-xinerama0 libfontconfig1 libdbus-1-3
```
**Build & run:**
```bash
chmod +x run_fritzing.sh
./run_fritzing.sh
```

#### Advanced Options
You can also invoke `tools/easy_build.py` directly:
* `python tools/easy_build.py` — Build and create the portable `dist/Fritzing` package without launching.
* `python tools/easy_build.py --run` — Build, package, and launch Fritzing.
* `python tools/easy_build.py --skip-package --run` — Build only (skip portable packaging) and launch.
* `python tools/easy_build.py --output-dir <path>` — Choose a custom output directory for the packaged app.

## Project Structure

* **help** - End-user documentation included with the app. 

* **parts** - All the part definitions, including meta data (.fzp) and graphics (.svg), as well as some utility tools. They are kept in a separate repository at [https://github.com/fritzing/fritzing-parts](http://github.com/fritzing/fritzing-parts) and only linked from here.

* **pri** - Submodule definitions for Qt

* **resources** - Binaries and definitions that are supposed not to be touched by users, such as fonts, images, special parts, etc.

* **sketches** - Example circuits/sketches shipped with the application

* **src** - Application logic!

* **tools** - Utility tools for making releases, converting parts, etc.

* **translations** - Language translations

## Credits

The Fritzing app was maintained by the Friends-of-Fritzing e.V., a non-profit foundation based in Berlin, Germany. The project has grown out of a state-funded research project at the [Interaction Design Lab](http://idl.fh-potsdam.de) at [Potsdam University of Applied Sciences](http://fh-potsdam.de). 

The founding team consists of Prof. Reto Wettach, André Knörig, Jonathan Cohen, and Stefan Hermann. Many [fantastic people](http://fritzing.org/about/people/) have contributed to it over the years.

Since 2019, the project is maintained by Kjell Morgenstern, with great support from Peter Van Epp, André Knörig, and AISLER.

The Fritzing app is written on top of the [Qt cross-platform framework](http://qt-project.org).

## Licensing

The source code of Fritzing is under GNU GPL v3, the documentation and part designs under Creative Commons Attribution-ShareALike 3.0 Unported. The full texts of these licenses are shipped with this download.

This means that you can create your own variation of Fritzing, as long as you credit us and also publish it under GPL. Similarly, you may re-publish our documentation, as long as you credit us, and publish it under the same
license. You may publish circuits and diagrams that you create with Fritzing and that use our graphics, again as long as you credit us, and
publish your works under the same license.  A credit can be as simple as "this image was created with Fritzing."

Lookup [our FAQs](http://fritzing.org/faq/) for more details on licensing.

[~help wanted]: https://img.shields.io/badge/-help%20wanted-%23159818
[~easy start]: https://img.shields.io/badge/-easy%20start-%2333AAFF
[~challenging start]: https://img.shields.io/badge/-challenging%20start-%235500EE

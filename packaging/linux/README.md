# Frontier Studio for Linux

The 0.4.1 Linux preview packages the public Studio 21 baseline for x86-64. Download the package for your distribution from [Releases](https://github.com/RedWoodOG/Frontier-Studio/releases) and open a terminal in the download folder.

**Debian 13 (trixie), amd64**

    sudo apt install ./frontier-studio_0.4.1-1_amd64.deb

**Arch Linux, x86_64** on an up-to-date system

    sudo pacman -U ./frontier-studio-0.4.1-1-x86_64.pkg.tar.zst

Run `frontier-studio` as your normal desktop user or choose Frontier Studio in the applications menu. The local service opens your default browser. Closing the tab leaves the server running. To stop it, use Ctrl+C if started from a terminal, or stop the process using the desktop system monitor. The service uses 127.0.0.1 port 18779. Only one account can occupy that port at a time.

The ledger lives under `$XDG_DATA_HOME/frontier-studio`, normally `~/.local/share/frontier-studio`. Back up your ledger and game files separately. Package removal leaves user data alone. Use `sudo apt remove frontier-studio` or `sudo pacman -R frontier-studio`.

Use `frontier-studio --cli --help` to explore commands. For a local stdio MCP client set the command to `/usr/bin/frontier-studio` and the arguments to `["--cli", "serve"]`. Only connect clients you trust. Project context may be sent to an AI provider by the client.

## Preview limits

The separate automatic continuity experiment, game projects, external engines and AI accounts are not bundled. Use a desktop browser and sign in to your AI tools separately. Native Windows window focusing, Windows-only archive execution and Windows-specific engine examples are unavailable on Linux. Start with disposable projects. The automated installation checks run headlessly and do not establish live desktop, file picker or game engine compatibility.

## Building

The Linux packages workflow runs packaging/linux/build.sh inside disposable Debian and Arch containers. It installs build dependencies and removes the tested package inside those containers. Do not run that script directly on a workstation. The Arch recipe expects a local git archive named studio.tar. The workflow substitutes its SHA-256 before invoking makepkg.

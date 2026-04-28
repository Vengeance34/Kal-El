"""Launch desktop applications. Smart resolution + helpful errors."""
from __future__ import annotations

import shutil
import subprocess
import sys

# alias -> canonical command name (no .exe). Anything in here is "known".
APP_ALIASES: dict[str, str] = {
    # ---- Browsers ----
    "chrome": "chrome",
    "google chrome": "chrome",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "ms edge": "msedge",
    "firefox": "firefox",
    "mozilla firefox": "firefox",
    "brave": "brave",
    "brave browser": "brave",
    "opera": "opera",
    "opera gx": "opera",
    "vivaldi": "vivaldi",
    "tor": "tor",
    "tor browser": "tor",
    "safari": "safari",
    "arc": "arc",

    # ---- Microsoft / Office ----
    "word": "winword",
    "ms word": "winword",
    "microsoft word": "winword",
    "excel": "excel",
    "ms excel": "excel",
    "microsoft excel": "excel",
    "powerpoint": "powerpnt",
    "ppt": "powerpnt",
    "ms powerpoint": "powerpnt",
    "outlook": "outlook",
    "onenote": "onenote",
    "onedrive": "onedrive",
    "teams": "teams",
    "ms teams": "teams",
    "microsoft teams": "teams",
    "skype": "skype",
    "to do": "ms-todo:",
    "microsoft to do": "ms-todo:",

    # ---- System / Windows built-ins ----
    "notepad": "notepad",
    "wordpad": "wordpad",
    "paint": "mspaint",
    "ms paint": "mspaint",
    "snipping tool": "snippingtool",
    "snip": "snippingtool",
    "calculator": "calc",
    "calc": "calc",
    "explorer": "explorer",
    "file explorer": "explorer",
    "files": "explorer",
    "this pc": "explorer",
    "task manager": "taskmgr",
    "control panel": "control",
    "settings": "ms-settings:",
    "registry editor": "regedit",
    "regedit": "regedit",
    "device manager": "devmgmt.msc",
    "disk management": "diskmgmt.msc",
    "services": "services.msc",
    "event viewer": "eventvwr",
    "command prompt": "cmd",
    "cmd": "cmd",
    "powershell": "powershell",
    "ps": "powershell",
    "windows terminal": "wt",
    "terminal": "wt",
    "run": "explorer.exe shell:RunCommand",
    "magnifier": "magnify",
    "on screen keyboard": "osk",
    "character map": "charmap",
    "system info": "msinfo32",
    "resource monitor": "resmon",
    "performance monitor": "perfmon",

    # ---- Developer / IDEs ----
    "vscode": "code",
    "vs code": "code",
    "visual studio code": "code",
    "code": "code",
    "visual studio": "devenv",
    "intellij": "idea64",
    "intellij idea": "idea64",
    "pycharm": "pycharm64",
    "webstorm": "webstorm64",
    "android studio": "studio64",
    "sublime": "subl",
    "sublime text": "subl",
    "atom": "atom",
    "notepad++": "notepad++",
    "notepad plus plus": "notepad++",
    "git bash": "git-bash",
    "github desktop": "githubdesktop",
    "docker": "docker desktop",
    "docker desktop": "docker desktop",
    "postman": "postman",
    "insomnia": "insomnia",
    "wireshark": "wireshark",
    "putty": "putty",
    "cursor": "cursor",

    # ---- Communication ----
    "discord": "discord",
    "slack": "slack",
    "zoom": "zoom",
    "telegram": "telegram",
    "signal": "signal",
    "whatsapp": "whatsapp",
    "messenger": "messenger",

    # ---- Media / Entertainment ----
    "spotify": "spotify",
    "vlc": "vlc",
    "vlc media player": "vlc",
    "media player": "wmplayer",
    "windows media player": "wmplayer",
    "groove": "mswindowsmusic:",
    "movies and tv": "mswindowsvideo:",
    "itunes": "itunes",
    "youtube music": "youtubemusic",
    "obs": "obs64",
    "obs studio": "obs64",
    "audacity": "audacity",
    "shotcut": "shotcut",
    "davinci": "resolve",
    "davinci resolve": "resolve",
    "premiere": "Adobe Premiere Pro.exe",
    "photoshop": "Photoshop.exe",
    "illustrator": "Illustrator.exe",
    "lightroom": "lightroom.exe",
    "gimp": "gimp",
    "inkscape": "inkscape",
    "krita": "krita",
    "blender": "blender",
    "figma": "figma",

    # ---- Gaming ----
    "steam": "steam",
    "epic": "EpicGamesLauncher",
    "epic games": "EpicGamesLauncher",
    "ea": "EADesktop",
    "ea app": "EADesktop",
    "battle net": "battle.net",
    "battlenet": "battle.net",
    "ubisoft connect": "upc",
    "gog galaxy": "GalaxyClient",
    "minecraft": "minecraft",
    "roblox": "roblox",

    # ---- Productivity / Notes ----
    "notion": "notion",
    "obsidian": "obsidian",
    "evernote": "evernote",
    "trello": "trello",
    "todoist": "todoist",
    "anytype": "anytype",

    # ---- Utilities ----
    "7zip": "7zfm",
    "7-zip": "7zfm",
    "winrar": "winrar",
    "everything": "everything",
    "powertoys": "PowerToys",
    "anydesk": "anydesk",
    "teamviewer": "teamviewer",
    "vmware": "vmware",
    "virtualbox": "virtualbox",
    "nordvpn": "nordvpn",
    "expressvpn": "expressvpn",
    "1password": "1password",
    "bitwarden": "bitwarden",
    "lastpass": "lastpass",

    # ---- Cloud / Drive ----
    "dropbox": "dropbox",
    "google drive": "googledrivefs",
}

BROWSERS = {"chrome", "edge", "firefox", "brave", "opera", "vivaldi", "tor", "safari", "arc", "browser"}


def is_known(name: str) -> bool:
    return name.strip().lower().rstrip(".!?,") in APP_ALIASES


def known_apps() -> list[str]:
    return sorted(set(APP_ALIASES.keys()))


def open_app(name: str) -> str:
    raw = name.strip().rstrip(".!?,")
    key = raw.lower()
    target = APP_ALIASES.get(key)
    if target is None:
        sample = ", ".join(sorted(APP_ALIASES)[:10])
        return (
            f"I don't recognize '{raw}'. I know things like {sample}... "
            "(type /apps for the full list)."
        )

    # Direct PATH resolution
    path = shutil.which(target) or shutil.which(target + ".exe")
    if path:
        try:
            _spawn_detached(path)
            return f"__OK__{raw}"
        except Exception as e:
            return f"Hmm, couldn't launch {raw}: {e}"

    # Windows: shell-resolved start (App Paths registry, ms-* protocols, .msc, etc.)
    if sys.platform.startswith("win"):
        try:
            r = subprocess.run(
                ["cmd", "/c", "start", "", target],
                capture_output=True,
                text=True,
                timeout=5,
            )
            err = (r.stderr or "") + (r.stdout or "")
            if "cannot find" in err.lower() or "not recognized" in err.lower():
                return f"Looks like {raw} isn't installed on this machine."
            return f"__OK__{raw}"
        except Exception as e:
            return f"Hmm, couldn't launch {raw}: {e}"

    if sys.platform == "darwin":
        try:
            subprocess.Popen(["open", "-a", raw])
            return f"__OK__{raw}"
        except Exception as e:
            return f"Couldn't open {raw}: {e}"

    return f"Couldn't find {raw} on this system."


def _spawn_detached(path: str) -> None:
    flags = 0
    if sys.platform.startswith("win"):
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
    subprocess.Popen(
        [path],
        creationflags=flags,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
    )

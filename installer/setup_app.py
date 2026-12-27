"""Windows installer for GGC-Landscape-mcp: copies the server and connects it to Claude Desktop."""
import json
import os
import shutil
import sys
import time
import zipfile
from pathlib import Path

NAME = KEY = "GGC-Landscape-mcp"
OLD_KEY, VERSION = "villa", "0.1.2"  # the name in Claude Desktop before 0.1.2
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\VillaLandscapeMCP"
CONFIG = "claude_desktop_config.json"


def base() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / "VillaLandscapeMCP"


def server() -> Path:
    return base() / "server" / "villa-landscape-mcp.exe"


def config_files() -> list[Path]:
    """Every place where Claude Desktop keeps its settings: the classic install and the Microsoft Store style package."""
    dirs = [p / "LocalCache" / "Roaming" / "Claude" for p in (Path(os.environ["LOCALAPPDATA"]) / "Packages").glob("Claude_*")]
    dirs.append(Path(os.environ["APPDATA"]) / "Claude")
    return [d / CONFIG for d in dirs if d.is_dir()]


def edit_config(path: Path, entry: dict | None) -> None:
    """Add (or with None remove) our server and keep everything else. The old file is saved beside it first."""
    text = path.read_text("utf-8-sig") if path.exists() else ""
    data = json.loads(text) if text.strip() else {}
    if not isinstance(data, dict) or not isinstance(data.get("mcpServers", {}), dict):
        raise ValueError(f"{path} has an unexpected format. It was left unchanged.")
    servers = data.get("mcpServers", {})
    old = servers.get(OLD_KEY)
    renamed = isinstance(old, dict) and old.get("command") == str(server())  # ours, not another tool called "villa"
    if entry is None and KEY not in servers and not renamed:
        return
    if path.exists():
        shutil.copy2(path, path.with_name(f"{path.stem}.backup-{time.strftime('%Y%m%d-%H%M%S')}.json"))
    if renamed:
        del servers[OLD_KEY]
    if entry is None:
        servers.pop(KEY, None)
    else:
        data.setdefault("mcpServers", {})[KEY] = entry
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    os.replace(tmp, path)


def install(company: str = "") -> list[Path]:
    files = config_files()
    if not files:
        raise RuntimeError("Claude Desktop was not found. Install it, open it once, then run this setup again.")
    for f in files:  # check before changing anything
        if f.exists() and f.read_text("utf-8-sig").strip():
            json.loads(f.read_text("utf-8-sig"))
    base().mkdir(parents=True, exist_ok=True)
    new = base() / "server.new"
    shutil.rmtree(new, ignore_errors=True)
    with zipfile.ZipFile(Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "server.zip") as z:
        z.extractall(new)
    old = server().parent
    if old.exists():
        try:
            shutil.rmtree(old)
        except PermissionError as e:
            raise RuntimeError("The tool is in use. Quit Claude Desktop from the tray icon, then try again.") from e
    new.rename(old)
    env = {"VILLA_MCP_OUTPUT": str(Path.home() / "villa-landscape-output")}
    if company.strip():
        env["VILLA_MCP_COMPANY"] = company.strip()
    for f in files:
        edit_config(f, {"command": str(server()), "args": [], "env": env})
    if getattr(sys, "frozen", False):
        me = base() / "setup.exe"
        if Path(sys.executable).resolve() != me.resolve():
            shutil.copy2(sys.executable, me)
        register(me)
    return files


def register(me: Path) -> None:
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
        for n, v in (("DisplayName", NAME), ("DisplayVersion", VERSION), ("Publisher", "Gulf Gardens Company"),
                     ("UninstallString", f'"{me}" --uninstall'), ("InstallLocation", str(base()))):
            winreg.SetValueEx(k, n, 0, winreg.REG_SZ, v)


def uninstall() -> None:
    """Remove the server and its settings. Project files in villa-landscape-output stay."""
    for f in config_files():
        if f.exists():
            edit_config(f, None)
    if server().parent.exists():
        shutil.rmtree(server().parent)
    if sys.platform == "win32":
        import winreg
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
        except FileNotFoundError:
            pass


def rtl(text: str) -> str:
    """Windows draws each line left to right unless it is marked. Mark every line that has Arabic in it."""
    return "\n".join(f"\u202b{t}\u202c" if any("\u0600" <= c <= "\u06ff" for c in t) else t for t in text.split("\n"))


def window(removing: bool = False) -> None:
    import tkinter as tk
    from tkinter import messagebox
    green, gold, cream = "#1B4D2E", "#C8A96E", "#F5F1E8"
    w = tk.Tk()
    w.title(NAME)
    w.configure(bg=cream)
    w.resizable(False, False)
    head = tk.Frame(w, bg=green)
    head.pack(fill="x")
    tk.Label(head, text=NAME, bg=green, fg="white", font=("Segoe UI", 18, "bold")).pack(padx=30, pady=(18, 0))
    tk.Label(head, text=f"Gulf Gardens Company   |   {VERSION}", bg=green, fg=gold, font=("Segoe UI", 10)).pack(pady=(0, 14))
    body = tk.Frame(w, bg=cream)
    body.pack(padx=30, pady=18)
    say = lambda t, **k: tk.Label(body, text=rtl(t), bg=cream, fg="#222", font=("Segoe UI", 11), wraplength=440, **k)
    say("تصميم مبدئي وكميات وتسعير للفيلات والحدائق\nداخل برنامج Claude Desktop").pack(pady=(0, 14))
    say("اسم شركتك على جداول الكميات (اختياري)").pack()
    company = tk.Entry(body, width=42, font=("Segoe UI", 11), justify="center")
    company.pack(pady=(4, 14))

    def run(job, done):
        try:
            job()
        except Exception as e:  # shown to the user, never swallowed
            messagebox.showerror(NAME, str(e))
        else:
            messagebox.showinfo(NAME, rtl(done))
            w.destroy()

    row = tk.Frame(body, bg=cream)
    row.pack()
    tk.Button(row, text=rtl("تثبيت  Install"), bg=green, fg="white", relief="flat", font=("Segoe UI", 12, "bold"), padx=24, pady=6,
              command=lambda: run(lambda: install(company.get()), "تم التثبيت. \nأغلق Claude Desktop من أيقونته بجوار الساعة، ثم افتحه من جديد.\n\nInstalled. Quit Claude Desktop from its tray icon, then open it again.")).pack(side="left", padx=6)
    remove = tk.Button(row, text=rtl("إزالة  Remove"), relief="flat", font=("Segoe UI", 11), padx=14, pady=7,
                       command=lambda: run(uninstall, "تمت الإزالة. ملفات مشاريعك محفوظة.\n\nRemoved. Your project files are kept."))
    remove.pack(side="left", padx=6)
    if not server().exists():
        remove.configure(state="disabled")
    say("بالتثبيت أنت توافق على ترخيص PolyForm Perimeter 1.0.1\nالناتج مبدئي ويحتاج مراجعة مهندس قبل التنفيذ.").pack(pady=(16, 0))
    if removing:
        company.configure(state="disabled")
    w.mainloop()


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--install" in a:
        i = a.index("--company") + 1 if "--company" in a else 0
        install(a[i] if i else "")
    elif "--uninstall" in a and "--quiet" in a:
        uninstall()
    else:
        window("--uninstall" in a)

"""
Startup Manager - Comprehensive Windows Startup Items GUI
Covers: Registry Run keys, Startup folders, Winlogon, Services, Scheduled Tasks
Requires: Windows
"""

import tkinter as tk
from tkinter import ttk, messagebox
import winreg
import os
import sys
import ctypes
import subprocess
from pathlib import Path


REGISTRY_RUN_PATHS = [
    (winreg.HKEY_CURRENT_USER,  r"Software\Microsoft\Windows\CurrentVersion\Run",                    "HKCU\\Run"),
    (winreg.HKEY_CURRENT_USER,  r"Software\Microsoft\Windows\CurrentVersion\RunOnce",                "HKCU\\RunOnce"),
    (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run",                    "HKLM\\Run"),
    (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\RunOnce",                "HKLM\\RunOnce"),
    (winreg.HKEY_LOCAL_MACHINE, r"Software\Wow6432Node\Microsoft\Windows\CurrentVersion\Run",        "HKLM\\Run (32-bit)"),
    (winreg.HKEY_LOCAL_MACHINE, r"Software\Wow6432Node\Microsoft\Windows\CurrentVersion\RunOnce",    "HKLM\\RunOnce (32-bit)"),
    (winreg.HKEY_CURRENT_USER,  r"Software\Microsoft\Windows NT\CurrentVersion\Windows",             "HKCU\\NT\\Windows"),
    (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows NT\CurrentVersion\Windows",             "HKLM\\NT\\Windows"),
]

WINLOGON_PATHS = [
    (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows NT\CurrentVersion\Winlogon", "HKLM\\Winlogon"),
    (winreg.HKEY_CURRENT_USER,  r"Software\Microsoft\Windows NT\CurrentVersion\Winlogon", "HKCU\\Winlogon"),
]
WINLOGON_VALUES = {"Shell", "Userinit", "AppInit_DLLs", "GinaDLL", "Taskman"}


STARTUP_FOLDERS = {
    "User Startup":      Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup",
    "All Users Startup": Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup",
}


DARK_BG    = "#0f1117"
PANEL_BG   = "#171c26"
BORDER     = "#2a3140"
ACCENT     = "#3b82f6"
ACCENT_HOV = "#2563eb"
DANGER     = "#ef4444"
DANGER_HOV = "#dc2626"
TEXT_PRI   = "#e8ecf1"
TEXT_SEC   = "#8b96a8"
ROW_ALT    = "#1c2030"
SEL_BG     = "#1e3a5f"

CAT_COLORS = {
    "Registry":       ("#1a2240", "#1e2848", "#7b9ef0"),
    "Winlogon":       ("#281a40", "#2e1f4a", "#b07de8"),
    "File":           ("#162b22", "#1a3028", "#4dba87"),
    "Service":        ("#2a2010", "#302614", "#d4a843"),
    "Scheduled Task": ("#2a1515", "#301a1a", "#e07070"),
}



def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _blank_entry(**kwargs):
    base = {"source": "", "name": "", "command": "", "category": "",
            "hive": None, "subkey": None, "reg_name": None,
            "path": None, "svc_name": None, "task_path": None}
    base.update(kwargs)
    return base


def _reg_entries(hive, subkey, label, category="Registry", value_filter=None):
    entries = []
    try:
        key = winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ)
    except OSError:
        return entries
    try:
        i = 0
        while True:
            try:
                name, value, _ = winreg.EnumValue(key, i)
                if value_filter and name not in value_filter:
                    i += 1
                    continue
                entries.append(_blank_entry(
                    source=label, name=name, command=value,
                    category=category, hive=hive, subkey=subkey, reg_name=name))
                i += 1
            except OSError:
                break
    finally:
        winreg.CloseKey(key)
    return entries


def collect_registry_entries():
    entries = []
    for hive, subkey, label in REGISTRY_RUN_PATHS:
        entries.extend(_reg_entries(hive, subkey, label))
    return entries


def collect_winlogon_entries():
    entries = []
    for hive, subkey, label in WINLOGON_PATHS:
        entries.extend(_reg_entries(hive, subkey, label,
                                    category="Winlogon",
                                    value_filter=WINLOGON_VALUES))
    return entries


def collect_folder_entries():
    entries = []
    for label, folder in STARTUP_FOLDERS.items():
        if not folder.exists():
            continue
        for item in sorted(folder.iterdir()):
            if item.is_file():
                entries.append(_blank_entry(
                    source=label, name=item.stem,
                    command=str(item), category="File", path=item))
    return entries


def collect_service_entries():
    entries = []
    svc_key_path = r"System\CurrentControlSet\Services"
    try:
        svc_root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                   svc_key_path, 0, winreg.KEY_READ)
    except OSError:
        return entries

    start_labels = {0: "Boot", 1: "System", 2: "Automatic"}
    i = 0
    while True:
        try:
            svc_name = winreg.EnumKey(svc_root, i)
            i += 1
        except OSError:
            break
        try:
            svc_key = winreg.OpenKey(svc_root, svc_name, 0, winreg.KEY_READ)
            try:
                start_val, _ = winreg.QueryValueEx(svc_key, "Start")
                if start_val not in (0, 1, 2):
                    continue
                try:
                    display_name, _ = winreg.QueryValueEx(svc_key, "DisplayName")
                except OSError:
                    display_name = svc_name
                try:
                    image_path, _ = winreg.QueryValueEx(svc_key, "ImagePath")
                except OSError:
                    image_path = ""
                entries.append(_blank_entry(
                    source=f"Services ({start_labels[start_val]})",
                    name=display_name or svc_name,
                    command=image_path,
                    category="Service",
                    hive=winreg.HKEY_LOCAL_MACHINE,
                    subkey=f"{svc_key_path}\\{svc_name}",
                    reg_name="Start",
                    svc_name=svc_name))
            except OSError:
                pass
            finally:
                winreg.CloseKey(svc_key)
        except OSError:
            pass
    winreg.CloseKey(svc_root)
    return entries


def collect_task_entries():
    entries = []
    try:
        result = subprocess.run(
            ["schtasks", "/query", "/fo", "CSV", "/v"],
            capture_output=True, text=True, timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW)
        if not result.stdout:
            return entries
        import csv, io
        reader = csv.DictReader(io.StringIO(result.stdout))
        seen = set()
        for row in reader:
            task_name     = row.get("TaskName", "").strip()
            schedule_type = row.get("Schedule Type", "").strip().lower()
            status        = row.get("Status", "").strip()
            task_to_run   = row.get("Task To Run", "").strip()
            if task_name in seen:
                continue
            if not any(kw in schedule_type for kw in
                       ("at logon", "at startup", "on idle",
                        "at log on", "when computer starts")):
                continue
            seen.add(task_name)
            source = "Scheduled Task (Disabled)" if status.lower() == "disabled" \
                     else "Scheduled Task"
            entries.append(_blank_entry(
                source=source,
                name=task_name.lstrip("\\"),
                command=task_to_run,
                category="Scheduled Task",
                task_path=task_name))
    except Exception:
        pass
    return entries


def collect_all():
    results = []
    results.extend(collect_registry_entries())
    results.extend(collect_winlogon_entries())
    results.extend(collect_folder_entries())
    results.extend(collect_service_entries())
    results.extend(collect_task_entries())
    return results




def delete_entry(entry):
    cat = entry["category"]
    if cat in ("Registry", "Winlogon"):
        try:
            key = winreg.OpenKey(entry["hive"], entry["subkey"], 0,
                                 winreg.KEY_SET_VALUE)
            winreg.DeleteValue(key, entry["reg_name"])
            winreg.CloseKey(key)
            return True, None
        except PermissionError:
            return False, "Permission denied — run as Administrator."
        except Exception as e:
            return False, str(e)

    elif cat == "File":
        try:
            os.remove(entry["path"])
            return True, None
        except PermissionError:
            return False, "Permission denied — run as Administrator."
        except Exception as e:
            return False, str(e)

    elif cat == "Service":
        try:
            key = winreg.OpenKey(entry["hive"], entry["subkey"], 0,
                                 winreg.KEY_SET_VALUE)
            winreg.SetValueEx(key, "Start", 0, winreg.REG_DWORD, 4)
            winreg.CloseKey(key)
            return True, None
        except PermissionError:
            return False, "Permission denied — run as Administrator."
        except Exception as e:
            return False, str(e)

    elif cat == "Scheduled Task":
        try:
            result = subprocess.run(
                ["schtasks", "/delete", "/tn", entry["task_path"], "/f"],
                capture_output=True, text=True, timeout=15,
                creationflags=subprocess.CREATE_NO_WINDOW)
            if result.returncode == 0:
                return True, None
            return False, result.stderr.strip() or "schtasks delete failed."
        except PermissionError:
            return False, "Permission denied — run as Administrator."
        except Exception as e:
            return False, str(e)

    return False, "Unknown entry type."





class StartupManagerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Startup Manager — Extended")
        self.geometry("1200x740")
        self.minsize(920, 520)
        self.configure(bg=DARK_BG)

        self._entries    = []
        self._filtered   = []
        self._vars       = {}
        self._filter_cat = tk.StringVar(value="All")
        self._search_var = tk.StringVar()

        self._build_ui()
        self._create_context_menu()
        self._search_var.trace_add("write", lambda *_: self._apply_filter())
        self.after(120, self._load)


    def _create_context_menu(self):
        self._context_menu = tk.Menu(self, tearoff=0, bg=PANEL_BG, fg=TEXT_PRI,
                                     activebackground=ACCENT, activeforeground="white",
                                     relief="flat", bd=1)

        self._context_menu.add_command(label="Open", 
                                       command=self._open_item)
        self._context_menu.add_command(label="Open File Location", 
                                       command=self._open_file_location)
        self._context_menu.add_command(label="Delete / Disable", 
                                       command=self._delete_selected_from_menu)
        self._context_menu.add_separator()
        self._context_menu.add_command(label="Copy Path / Command", 
                                       command=self._copy_to_clipboard)
        self._context_menu.add_command(label="Run as Administrator", 
                                       command=self._run_as_admin)


        self._tree.bind("<Button-3>", self._show_context_menu)

    def _show_context_menu(self, event):
        iid = self._tree.identify_row(event.y)
        if not iid:
            return

        self._tree.selection_set(iid)
        self._current_right_click_iid = iid
        entry = self._filtered[int(iid)]

        menu = self._context_menu
        has_path = bool(entry.get("command") or entry.get("path"))

        for i in range(menu.index("end") + 1):
            try:
                label = menu.entrycget(i, "label")
                if label == "Open":
                    state = "normal" if has_path else "disabled"
                    menu.entryconfig(i, state=state)
                elif label == "Run as Administrator":
                    menu.entryconfig(i, state="normal" if has_path else "disabled")
            except:
                pass

        self._context_menu.post(event.x_root, event.y_root)



    def _open_item(self):
        """Directly open / run the item"""
        if not hasattr(self, '_current_right_click_iid'):
            return
        entry = self._filtered[int(self._current_right_click_iid)]
        
        path = entry.get("path") or entry.get("command")
        if not path:
            return

        try:
            if entry["category"] == "File":
                os.startfile(str(path))
            else:
                subprocess.Popen(str(path), shell=True, creationflags=subprocess.CREATE_NO_WINDOW)
        except Exception as e:
            messagebox.showerror("Error", f"Could not open:\n{str(e)}")

    def _open_file_location(self):
        """Improved Smart Location Opener with direct Registry navigation"""
        if not hasattr(self, '_current_right_click_iid'):
            return
        entry = self._filtered[int(self._current_right_click_iid)]

        if entry["category"] in ("Registry", "Winlogon"):
            if entry.get("hive") and entry.get("subkey"):
                try:

                    hive_name = {
                        winreg.HKEY_CURRENT_USER: "HKEY_CURRENT_USER",
                        winreg.HKEY_LOCAL_MACHINE: "HKEY_LOCAL_MACHINE",
                        winreg.HKEY_CLASSES_ROOT: "HKEY_CLASSES_ROOT",
                        winreg.HKEY_USERS: "HKEY_USERS"
                    }.get(entry["hive"], "HKEY_CURRENT_USER")

                    full_path = f"{hive_name}\\{entry['subkey']}"


                    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                       r"Software\Microsoft\Windows\CurrentVersion\Applets\Regedit",
                                       0, winreg.KEY_SET_VALUE)
                    winreg.SetValueEx(key, "LastKey", 0, winreg.REG_SZ, full_path)
                    winreg.CloseKey(key)


                    subprocess.Popen('regedit', creationflags=subprocess.CREATE_NO_WINDOW)
                    return

                except Exception as e:
                    print("Regedit navigation failed:", e)
                    subprocess.Popen('regedit', creationflags=subprocess.CREATE_NO_WINDOW)
                    return


        raw = entry.get("path") or entry.get("command") or ""
        if not raw:
            messagebox.showinfo("Info", "No path available.")
            return

        raw = str(raw).strip()


        candidates = []
        cleaned = raw.strip('"\'')
        
        if os.path.isfile(cleaned):
            candidates.append(cleaned)
        if os.path.isfile(raw):
            candidates.append(raw)

        first = cleaned.split()[0] if cleaned else ""
        if os.path.isfile(first):
            candidates.append(first)


        expanded = os.path.expandvars(cleaned)
        if os.path.isfile(expanded):
            candidates.append(expanded)


        for path in candidates:
            try:
                if os.path.isfile(path):
                    subprocess.run(['explorer', '/select,', path],
                                   creationflags=subprocess.CREATE_NO_WINDOW)
                    return
            except:
                continue

        messagebox.showinfo("Info", 
            "Could not open file location.\n\n"
            "This might be a system service, rundll32 entry, or internal component.")
    def _delete_selected_from_menu(self):
        if hasattr(self, '_current_right_click_iid'):
            iid = self._current_right_click_iid
            if iid in self._vars:
                self._vars[iid].set(True)
            self._delete_selected()

    def _copy_to_clipboard(self):
        if not hasattr(self, '_current_right_click_iid'):
            return
        entry = self._filtered[int(self._current_right_click_iid)]
        text = entry.get("command") or entry.get("path") or entry.get("name", "")
        if text:
            self.clipboard_clear()
            self.clipboard_append(str(text))
            messagebox.showinfo("Copied", "Copied to clipboard.")

    def _run_as_admin(self):
        """Run the item as Administrator"""
        if not hasattr(self, '_current_right_click_iid'):
            return
        entry = self._filtered[int(self._current_right_click_iid)]
        
        cmd = entry.get("command") or entry.get("path")
        if not cmd:
            return

        try:

            ps_command = f'Start-Process "{cmd}" -Verb RunAs'
            subprocess.run(['powershell', '-Command', ps_command], 
                         creationflags=subprocess.CREATE_NO_WINDOW)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to run as Administrator:\n{str(e)}")

    def _build_ui(self):
        self._style_widgets()



        hdr = tk.Frame(self, bg=PANEL_BG, pady=16)
        hdr.pack(fill="x", padx=18, pady=(18, 8))
        tk.Label(hdr, text="Startup Manager", font=("Segoe UI", 18, "bold"),
                 bg=PANEL_BG, fg=TEXT_PRI).pack(side="left")
        self._admin_lbl = tk.Label(hdr, text="", font=("Segoe UI", 10),
                                   bg=PANEL_BG, fg=TEXT_SEC)
        self._admin_lbl.pack(side="left", padx=(12, 0))
        self._refresh_btn = tk.Button(
            hdr, text="Refresh", command=self._load,
            font=("Segoe UI", 10), bg=ACCENT, fg="white",
            activebackground=ACCENT_HOV, activeforeground="white",
            relief="flat", padx=14, pady=7, cursor="hand2")
        self._refresh_btn.pack(side="right")


        pill_frame = tk.Frame(self, bg=DARK_BG, pady=6)
        pill_frame.pack(fill="x", padx=18)
        self._pill_btns = {}
        for cat in ["All", "Registry", "Winlogon", "File", "Service", "Scheduled Task"]:
            btn = tk.Button(pill_frame, text=cat,
                            font=("Segoe UI", 9), relief="flat",
                            padx=12, pady=6, cursor="hand2",
                            bg=BORDER, fg=TEXT_PRI,
                            activebackground=ACCENT, activeforeground="white",
                            command=lambda c=cat: self._set_cat(c))
            btn.pack(side="left", padx=4)
            self._pill_btns[cat] = btn
        self._refresh_pills()


        bar = tk.Frame(self, bg=DARK_BG, pady=8)
        bar.pack(fill="x", padx=18)
        self._se = tk.Entry(bar, textvariable=self._search_var,
                            font=("Segoe UI", 10), bg=PANEL_BG, fg=TEXT_PRI,
                            insertbackground=TEXT_PRI, relief="flat", bd=0, width=38,
                            highlightbackground=BORDER, highlightthickness=1)
        self._se.pack(side="left", padx=(0, 20), ipady=8)
        self._se.insert(0, "Search…")
        self._se.bind("<FocusIn>",  self._clr_ph)
        self._se.bind("<FocusOut>", self._set_ph)

        self._count_lbl = tk.Label(bar, text="", font=("Segoe UI", 9),
                                   bg=DARK_BG, fg=TEXT_SEC)
        self._count_lbl.pack(side="right", padx=16)
        tk.Button(bar, text="Select None", command=self._select_none,
                  font=("Segoe UI", 9), bg=BORDER, fg=TEXT_PRI,
                  relief="flat", padx=10, pady=6, cursor="hand2").pack(side="right", padx=6)
        tk.Button(bar, text="Select All", command=self._select_all,
                  font=("Segoe UI", 9), bg=BORDER, fg=TEXT_PRI,
                  relief="flat", padx=10, pady=6, cursor="hand2").pack(side="right")

        tvf = tk.Frame(self, bg=DARK_BG)
        tvf.pack(fill="both", expand=True, padx=18, pady=(6, 0))
        cols = ("check", "category", "name", "source", "command")
        self._tree = ttk.Treeview(tvf, columns=cols, show="headings",
                                  selectmode="browse")
        self._tree.heading("check",    text="",       anchor="center")
        self._tree.heading("category", text="Type",    anchor="center")
        self._tree.heading("name",     text="Name",    anchor="w")
        self._tree.heading("source",   text="Source",  anchor="w")
        self._tree.heading("command",  text="Command / Path", anchor="w")
        self._tree.column("check",    width=38,  minwidth=38,  stretch=False, anchor="center")
        self._tree.column("category", width=120, minwidth=90,  stretch=False, anchor="center")
        self._tree.column("name",     width=220, minwidth=140, stretch=False, anchor="w")
        self._tree.column("source",   width=180, minwidth=110, stretch=False, anchor="w")
        self._tree.column("command",  width=560, minwidth=220, stretch=True,  anchor="w")
        vsb = ttk.Scrollbar(tvf, orient="vertical",   command=self._tree.yview)
        hsb = ttk.Scrollbar(tvf, orient="horizontal", command=self._tree.xview)
        self._tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self._tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tvf.rowconfigure(0, weight=1)
        tvf.columnconfigure(0, weight=1)
        self._tree.bind("<Button-1>", self._on_click)


        bot = tk.Frame(self, bg=PANEL_BG, pady=12)
        bot.pack(fill="x", padx=18, pady=(8, 18))
        self._status = tk.Label(bot, text="Loading…", font=("Segoe UI", 10),
                                bg=PANEL_BG, fg=TEXT_SEC)
        self._status.pack(side="left")

        legend = tk.Frame(bot, bg=PANEL_BG)
        legend.pack(side="left", padx=18)
        for cat, (bg0, bg1, fg) in CAT_COLORS.items():
            tk.Label(legend, text=f" {cat} ", font=("Segoe UI", 8),
                     bg=bg0, fg=fg, padx=6, pady=2).pack(side="left", padx=4)
                # Made By Exothermic
        made_by = tk.Label(bot, text="Made By Exothermic", 
                          font=("Segoe UI", 8), 
                          bg=PANEL_BG, 
                          fg="#5a6378") 
        made_by.pack(side="right", padx=18)

        self._del_btn = tk.Button(
            bot, text="Delete / Disable Selected",
            command=self._delete_selected,
            font=("Segoe UI", 10, "bold"),
            bg=DANGER, fg="white",
            activebackground=DANGER_HOV, activeforeground="white",
            relief="flat", padx=18, pady=8, cursor="hand2", state="disabled")
        self._del_btn.pack(side="right")

    def _style_widgets(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Treeview",
                    background=PANEL_BG, foreground=TEXT_PRI,
                    fieldbackground=PANEL_BG, rowheight=28,
                    font=("Segoe UI", 10), borderwidth=0)
        s.configure("Treeview.Heading",
                    background=DARK_BG, foreground=TEXT_SEC,
                    font=("Segoe UI", 9, "bold"), relief="flat",
                    bordercolor=BORDER)
        s.map("Treeview",
              background=[("selected", SEL_BG)],
              foreground=[("selected", TEXT_PRI)])
        s.configure("TEntry",
                    fieldbackground=PANEL_BG, background=PANEL_BG,
                    foreground=TEXT_PRI, bordercolor=BORDER,
                    selectbackground=SEL_BG, selectforeground=TEXT_PRI)
        for o in ("Vertical", "Horizontal"):
            s.configure(f"{o}.TScrollbar",
                        background=BORDER, troughcolor=DARK_BG,
                        arrowcolor=TEXT_SEC, borderwidth=0)



    def _load(self):
        self._status.config(text="Scanning… services & tasks may take a moment")
        self._refresh_btn.config(state="disabled")
        self.update_idletasks()
        self._entries = collect_all()
        self._vars = {}
        self._apply_filter()
        self._refresh_btn.config(state="normal")
        admin = is_admin()
        self._admin_lbl.config(
            text=" [Administrator]" if admin
            else " [Standard User — HKLM / Service changes need elevation]",
            fg="#55cc88" if admin else DANGER)

    def _apply_filter(self):
        q   = self._search_var.get().lower().strip()
        q   = "" if q in ("", "search…") else q
        cat = self._filter_cat.get()
        self._filtered = [
            e for e in self._entries
            if (cat == "All" or e["category"] == cat)
            and (not q or any(q in str(e[k] or "").lower()
                              for k in ("name", "command", "source", "category")))
        ]
        self._repopulate()
        self._refresh_pills()

    def _repopulate(self):
        self._tree.delete(*self._tree.get_children())
        for cat, (bg0, bg1, fg) in CAT_COLORS.items():
            self._tree.tag_configure(f"c_{cat}_0", background=bg0, foreground=fg)
            self._tree.tag_configure(f"c_{cat}_1", background=bg1, foreground=fg)
        for idx, e in enumerate(self._filtered):
            iid = str(idx)
            if iid not in self._vars:
                self._vars[iid] = tk.BooleanVar(value=False)
            chk = "☑" if self._vars[iid].get() else "☐"
            cmd = str(e["command"]) if e["command"] is not None else ""
            tag = f"c_{e['category']}_{idx % 2}"
            self._tree.insert("", "end", iid=iid, tags=(tag,),
                              values=(chk, e["category"], e["name"],
                                      e["source"], cmd))
        self._count_lbl.config(
            text=f"{len(self._filtered)} shown / {len(self._entries)} total")
        self._update_status()

    def _set_cat(self, cat):
        self._filter_cat.set(cat)
        self._apply_filter()

    def _refresh_pills(self):
        active = self._filter_cat.get()
        counts = {}
        for e in self._entries:
            counts[e["category"]] = counts.get(e["category"], 0) + 1
        for cat, btn in self._pill_btns.items():
            n = len(self._entries) if cat == "All" else counts.get(cat, 0)
            btn.config(text=f"{cat}  {n}",
                       bg=ACCENT if cat == active else BORDER,
                       fg="white"  if cat == active else TEXT_SEC)


    def _on_click(self, event):
        region = self._tree.identify_region(event.x, event.y)
        column = self._tree.identify_column(event.x)
        if region == "cell" and column == "#1":
            iid = self._tree.identify_row(event.y)
            if iid:
                self._toggle(iid)
                return "break"

    def _toggle(self, iid):
        if iid not in self._vars:
            self._vars[iid] = tk.BooleanVar(value=False)
        v = self._vars[iid]
        v.set(not v.get())
        self._tree.set(iid, "check", "☑" if v.get() else "☐")
        self._update_status()

    def _select_all(self):
        for iid in self._tree.get_children():
            if iid not in self._vars:
                self._vars[iid] = tk.BooleanVar(value=False)
            self._vars[iid].set(True)
            self._tree.set(iid, "check", "☑")
        self._update_status()

    def _select_none(self):
        for iid in self._tree.get_children():
            if iid in self._vars:
                self._vars[iid].set(False)
            self._tree.set(iid, "check", "☐")
        self._update_status()

    def _update_status(self):
        sel = sum(1 for iid in self._tree.get_children()
                  if self._vars.get(iid, tk.BooleanVar()).get())
        self._status.config(
            text=f"{len(self._filtered)} entries  •  {sel} selected")
        self._del_btn.config(state="normal" if sel else "disabled")



    def _delete_selected(self):
        iids = [iid for iid in self._tree.get_children()
                if self._vars.get(iid, tk.BooleanVar()).get()]
        if not iids:
            return
        sel = [self._filtered[int(iid)] for iid in iids]

        notes = []
        if any(e["category"] == "Service"        for e in sel):
            notes.append("• Services will be DISABLED (Start=4), not deleted.")
        if any(e["category"] == "Scheduled Task" for e in sel):
            notes.append("• Scheduled Tasks will be permanently deleted.")
        if any(e["category"] == "Winlogon"       for e in sel):
            notes.append("• Winlogon values control shell/login — be careful.")

        names = "\n".join(f"  [{e['category']}]  {e['name']}" for e in sel)
        note_str = ("\n\nNote:\n" + "\n".join(notes)) if notes else ""
        if not messagebox.askyesno(
            "Confirm Action",
            f"Perform action on {len(sel)} item(s)?\n\n{names}{note_str}",
            icon="warning"):
            return

        errors, done = [], 0
        for e in sel:
            ok, err = delete_entry(e)
            if ok:
                done += 1
            else:
                errors.append(f"{e['name']}: {err}")

        if errors:
            messagebox.showerror("Some actions failed",
                f"Succeeded: {done}  |  Failed: {len(errors)}\n\n" +
                "\n".join(errors))
        else:
            messagebox.showinfo("Done",
                f"Processed {done} item(s) successfully.\n"
                "A reboot may be needed for service changes to take effect.")
        self._load()


    def _clr_ph(self, _):
        if self._se.get() == "Search…":
            self._se.delete(0, "end")
            self._se.config(fg=TEXT_PRI)

    def _set_ph(self, _):
        if not self._se.get():
            self._se.insert(0, "Search…")
            self._se.config(fg=TEXT_SEC)




def main():
    if sys.platform != "win32":
        print("This tool is Windows-only.")
        sys.exit(1)
    app = StartupManagerApp()
    app.mainloop()


if __name__ == "__main__":
    main()

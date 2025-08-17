import os
import re
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# ---- Dépendances ----
try:
    import yt_dlp
except ImportError:
    raise SystemExit("yt-dlp n'est pas installé. Lance : py -m pip install --upgrade yt-dlp")

# ---- Config ----
APP_NAME = "MP3-MP4 Downloader"
AUTHOR_TAG = "Arakelian"
DEFAULT_DIR = Path(r"C:\Users\conta\Music\_Xtmp")

BROWSER_CHOICES = ["chrome","edge","firefox","chromium","opera","brave","vivaldi"]
PROFILE_CHOICES = ["Default","Profile 1","Profile 2","Profile 3"]

def ensure_output_dir(path: Path):
    path.mkdir(parents=True, exist_ok=True)

def slugify(name: str) -> str:
    name = name.strip()
    name = re.sub(r"[\\/<>:\"|?*\x00-\x1F]", "_", name)
    name = re.sub(r"\s+", " ", name)
    return name[:180]

class DownloaderGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("760x560")
        self.minsize(680, 520)
        self.configure(padx=14, pady=10)

        # Style
        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass

        # Vars
        self.url_var = tk.StringVar()
        self.format_var = tk.StringVar(value="mp3")
        self.title_var = tk.StringVar()
        self.dest_var = tk.StringVar(value=str(DEFAULT_DIR))
        self.progress_var = tk.DoubleVar(value=0.0)
        self.status_var = tk.StringVar(value="Prêt.")
        self.downloading = False
        self.current_thread = None
        self.last_output_file = None

        # Auth vars
        self.auth_mode = tk.StringVar(value="none")  # none | browser | file
        self.browser_var = tk.StringVar(value="chrome")
        self.profile_var = tk.StringVar(value="Default")
        self.cookies_file_var = tk.StringVar(value="")  # chemin cookies.txt

        # UI
        self._build_ui()
        self.bind("<Return>", lambda e: self.on_download())

    def _build_ui(self):
        # Header
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(header, text=APP_NAME, font=("Segoe UI", 14, "bold")).pack(side="left")
        ttk.Label(header, text=f"— par {AUTHOR_TAG}", foreground="#666").pack(side="left", padx=(8,0))

        main = ttk.Frame(self)
        main.pack(fill="both", expand=True)

        # URL
        ttk.Label(main, text="Lien (YouTube, Patreon, etc.)").grid(row=0, column=0, sticky="w")
        url_row = ttk.Frame(main)
        url_row.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(2,8))
        url_entry = ttk.Entry(url_row, textvariable=self.url_var)
        url_entry.pack(side="left", fill="x", expand=True)
        url_entry.focus()
        ttk.Button(url_row, text="Coller", command=self.paste_url).pack(side="left", padx=(8,0))

        # Format + titre
        ttk.Label(main, text="Format").grid(row=2, column=0, sticky="w")
        fmt_box = ttk.Frame(main)
        fmt_box.grid(row=3, column=0, sticky="w", pady=(2,8))
        ttk.Radiobutton(fmt_box, text="MP3 (audio)", value="mp3", variable=self.format_var).pack(side="left", padx=(0,12))
        ttk.Radiobutton(fmt_box, text="MP4 (vidéo)", value="mp4", variable=self.format_var).pack(side="left")

        ttk.Label(main, text="Titre du fichier (optionnel)").grid(row=2, column=1, sticky="w")
        ttk.Entry(main, textvariable=self.title_var).grid(row=3, column=1, columnspan=3, sticky="ew", pady=(2,8))

        # Dossier
        ttk.Label(main, text="Dossier de destination").grid(row=4, column=0, sticky="w")
        dest_row = ttk.Frame(main)
        dest_row.grid(row=5, column=0, columnspan=4, sticky="ew", pady=(2,8))
        ttk.Entry(dest_row, textvariable=self.dest_var).pack(side="left", fill="x", expand=True)
        ttk.Button(dest_row, text="Parcourir…", command=self.browse_dir).pack(side="left", padx=(8,0))

        # Onglet Auth
        nb = ttk.Notebook(main)
        nb.grid(row=6, column=0, columnspan=4, sticky="nsew", pady=(4,8))

        # Page "Sans authentification"
        page_none = ttk.Frame(nb)
        nb.add(page_none, text="Sans authentification")
        ttk.Label(page_none, text="Aucun cookie utilisé. Utile pour les vidéos publiques sans restriction.",
                  wraplength=680, foreground="#666").pack(anchor="w", padx=8, pady=8)
        ttk.Radiobutton(page_none, text="Mode actif", value="none", variable=self.auth_mode).pack(anchor="w", padx=8, pady=(0,8))

        # Page "Navigateur"
        page_browser = ttk.Frame(nb)
        nb.add(page_browser, text="Depuis navigateur")
        ttk.Label(page_browser, text="Utiliser les cookies de ton navigateur (YouTube 18+ / connexions).",
                  wraplength=680).pack(anchor="w", padx=8, pady=(8,4))
        rowb = ttk.Frame(page_browser)
        rowb.pack(fill="x", padx=8, pady=2)
        ttk.Label(rowb, text="Navigateur :").pack(side="left")
        ttk.Combobox(rowb, textvariable=self.browser_var, width=14, state="readonly",
                     values=BROWSER_CHOICES).pack(side="left", padx=(6,14))
        ttk.Label(rowb, text="Profil :").pack(side="left")
        ttk.Combobox(rowb, textvariable=self.profile_var, width=14, state="readonly",
                     values=PROFILE_CHOICES).pack(side="left", padx=(6,0))
        ttk.Radiobutton(page_browser, text="Mode actif", value="browser", variable=self.auth_mode).pack(anchor="w", padx=8, pady=8)
        ttk.Label(page_browser, text="Astuce : lance ton navigateur, connecté à YouTube, avant de télécharger.",
                  foreground="#666").pack(anchor="w", padx=8, pady=(0,8))

        # Page "cookies.txt"
        page_file = ttk.Frame(nb)
        nb.add(page_file, text="Depuis cookies.txt")
        ttk.Label(page_file, text="Sélectionne un fichier cookies.txt exporté (méthode la plus fiable si le navigateur est chiffré DPAPI).",
                  wraplength=680).pack(anchor="w", padx=8, pady=(8,4))
        rowf = ttk.Frame(page_file)
        rowf.pack(fill="x", padx=8, pady=2)
        ttk.Entry(rowf, textvariable=self.cookies_file_var).pack(side="left", fill="x", expand=True)
        ttk.Button(rowf, text="Choisir…", command=self.pick_cookiefile).pack(side="left", padx=(8,0))
        ttk.Radiobutton(page_file, text="Mode actif", value="file", variable=self.auth_mode).pack(anchor="w", padx=8, pady=8)
        ttk.Label(page_file, text="Exporter avec l’extension “Get cookies.txt LOCALLY” (Chrome/Edge/Opera) ou équivalent Firefox.",
                  foreground="#666", wraplength=680).pack(anchor="w", padx=8, pady=(0,8))

        # Progression
        self.pb = ttk.Progressbar(main, maximum=100, variable=self.progress_var)
        self.pb.grid(row=7, column=0, columnspan=4, sticky="ew", pady=(4,2))
        self.status_lbl = ttk.Label(main, textvariable=self.status_var)
        self.status_lbl.grid(row=8, column=0, columnspan=4, sticky="w", pady=(0,6))

        # Logs
        ttk.Label(main, text="Journal").grid(row=9, column=0, sticky="w")
        self.log = tk.Text(main, height=10, wrap="word")
        self.log.grid(row=10, column=0, columnspan=4, sticky="nsew", pady=(2,8))
        self.log.configure(state="disabled")

        # Boutons
        btns = ttk.Frame(main)
        btns.grid(row=11, column=0, columnspan=4, sticky="ew", pady=(2,0))
        self.btn_download = ttk.Button(btns, text="Télécharger", command=self.on_download)
        self.btn_download.pack(side="left")
        ttk.Button(btns, text="Ouvrir le dossier", command=self.open_folder).pack(side="left", padx=(8,0))
        ttk.Button(btns, text="Effacer le journal", command=self.clear_logs).pack(side="left", padx=(8,0))

        # Footer
        footer = ttk.Frame(self)
        footer.pack(fill="x", pady=(6,0))
        ttk.Label(
            footer,
            text="Certains contenus/DRM peuvent être bloqués par les CGU/DRM  •  MP3-MP4 Downloader — Arakelian",
            foreground="#777"
        ).pack(side="left")

        # Grid weights
        main.columnconfigure(0, weight=1)
        main.columnconfigure(1, weight=1)
        main.columnconfigure(2, weight=1)
        main.columnconfigure(3, weight=1)
        main.rowconfigure(10, weight=1)

    # --- UI helpers ---
    def paste_url(self):
        try:
            self.url_var.set(self.clipboard_get())
        except tk.TclError:
            pass

    def browse_dir(self):
        path = filedialog.askdirectory(initialdir=self.dest_var.get() or str(DEFAULT_DIR))
        if path:
            self.dest_var.set(path)

    def open_folder(self):
        path = Path(self.dest_var.get())
        if path.exists():
            os.startfile(path)
        else:
            messagebox.showwarning("Dossier introuvable", f"Le dossier n'existe pas :\n{path}")

    def pick_cookiefile(self):
        path = filedialog.askopenfilename(
            title="Choisir cookies.txt",
            filetypes=[("Cookies TXT", "*.txt"), ("Tous les fichiers", "*.*")]
        )
        if path:
            self.cookies_file_var.set(path)

    def clear_logs(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def log_write(self, text: str):
        self.log.configure(state="normal")
        self.log.insert("end", text.rstrip() + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def set_inputs_state(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        for w in self.children_recursive(self):
            try:
                if isinstance(w, (ttk.Entry, ttk.Combobox, ttk.Button, ttk.Radiobutton, ttk.Checkbutton)):
                    w.configure(state=state)
            except tk.TclError:
                continue
        self.btn_download.configure(state="normal" if enabled else "disabled")

    def children_recursive(self, widget):
        for child in widget.winfo_children():
            yield child
            yield from self.children_recursive(child)

    # --- Progress hook ---
    def _progress_hook(self, d):
        if d.get('status') == 'downloading':
            try:
                pct = float(d.get('_percent_str', '0%').strip().strip('%'))
                self.progress_var.set(pct)
            except Exception:
                pass
            speed = d.get('_speed_str', '')
            eta = d.get('_eta_str', '')
            self.status_var.set(f"Téléchargement… {self.progress_var.get():.1f}% | {speed} | ETA {eta}")
        elif d.get('status') == 'finished':
            self.progress_var.set(100)
            self.status_var.set("Conversion/Finalisation…")
        self.update_idletasks()

    def _build_ydl_opts(self, dest: Path, fmt: str, base: str):
        ydl_opts = {
            "outtmpl": str(dest / (base + ".%(ext)s")),
            "noplaylist": True,
            "ignoreerrors": False,
            "restrictfilenames": True,
            "quiet": True,
            "no_warnings": False,
            "progress_hooks": [self._progress_hook],
            "postprocessors": [],
            "logger": self._YDLLogger(self),
        }
        if fmt == "mp3":
            ydl_opts.update({
                "format": "bestaudio/best",
                "postprocessors": [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }],
            })
        else:
            ydl_opts.update({
                "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                "postprocessors": [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}],
            })
        # Auth
        if self.auth_mode.get() == "browser":
            browser = self.browser_var.get().lower()
            prof = self.profile_var.get()
            # yt-dlp accepte ("chrome", "Profile 1") ou ("chrome",) pour profil par défaut
            if prof:
                ydl_opts["cookiesfrombrowser"] = (browser, prof)
            else:
                ydl_opts["cookiesfrombrowser"] = (browser,)
        elif self.auth_mode.get() == "file":
            cookiefile = self.cookies_file_var.get().strip()
            if cookiefile:
                ydl_opts["cookiefile"] = cookiefile
        return ydl_opts

    def on_download(self):
        if self.downloading:
            return
        url = self.url_var.get().strip()
        if not url.startswith("http"):
            messagebox.showerror("Lien invalide", "Merci de coller une URL valide (http/https).")
            return

        dest = Path(self.dest_var.get() or str(DEFAULT_DIR))
        try:
            ensure_output_dir(dest)
        except Exception as e:
            messagebox.showerror("Dossier invalide", f"Impossible de créer le dossier :\n{e}")
            return

        fmt = self.format_var.get()
        custom_title = slugify(self.title_var.get().strip()) if self.title_var.get().strip() else ""
        base = custom_title if custom_title else "%(title)s"

        def task():
            self.downloading = True
            self.set_inputs_state(False)
            self.progress_var.set(0)
            self.status_var.set("Initialisation…")
            self.log_write(f"Destination : {dest}")
            self.log_write(f"Format : {fmt.upper()}")

            # Hook pour retenir le nom final
            def on_postproc(d):
                if isinstance(d, dict) and d.get('status') == 'finished':
                    self.last_output_file = d.get('info_dict', {}).get('_filename')
            ydl_opts = self._build_ydl_opts(dest, fmt, base)
            ydl_opts["progress_hooks"].append(on_postproc)

            # Log du mode d’auth
            mode = self.auth_mode.get()
            if mode == "browser":
                self.log_write(f"Cookies : depuis {self.browser_var.get()} ({self.profile_var.get()})")
            elif mode == "file" and self.cookies_file_var.get().strip():
                self.log_write(f"Cookies : fichier {self.cookies_file_var.get().strip()}")
            else:
                self.log_write("Cookies : aucun")

            try:
                try:
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        ydl.download([url])
                except Exception as e1:
                    # Si DPAPI/Browser échoue → fallback cookies.txt si dispo
                    msg = str(e1).lower()
                    dpapi_fail = "dpapi" in msg or "decrypt" in msg
                    browser_selected = (mode == "browser")
                    cookiefile = self.cookies_file_var.get().strip()
                    if dpapi_fail and browser_selected and cookiefile:
                        self.log_write("⚠️ Cookies navigateur chiffrés (DPAPI). Bascule sur cookies.txt…")
                        ydl_opts.pop("cookiesfrombrowser", None)
                        ydl_opts["cookiefile"] = cookiefile
                        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                            ydl.download([url])
                    else:
                        raise

                self.status_var.set("✅ Terminé.")
                self.log_write("Téléchargement terminé.")
                if self.last_output_file:
                    self.log_write(f"Fichier : {self.last_output_file}")
                messagebox.showinfo("Terminé", f"Fichier enregistré dans :\n{dest}")
            except yt_dlp.utils.DownloadError as e:
                self.status_var.set("❌ Échec.")
                self.log_write(f"Erreur yt-dlp : {e}")
                low = str(e).lower()
                if "confirm your age" in low or "sign in" in low or "unauthorized" in low or "403" in low:
                    self.log_write("Conseil : utilise l’onglet « Depuis cookies.txt » (export via extension).")
                    messagebox.showwarning(
                        "Connexion requise",
                        "Cette vidéo peut nécessiter des cookies valides.\n"
                        "Utilise l’onglet « Depuis cookies.txt » et sélectionne un cookies.txt exporté."
                    )
                elif "dpapi" in low or "decrypt" in low:
                    self.log_write("Le navigateur chiffre les cookies (DPAPI). Utilise un cookies.txt exporté.")
                    messagebox.showwarning(
                        "Cookies chiffrés (DPAPI)",
                        "Le navigateur chiffre tes cookies. Sélectionne un cookies.txt exporté dans l’onglet dédié."
                    )
                else:
                    messagebox.showerror("Échec du téléchargement", str(e))
            except Exception as e:
                self.status_var.set("❌ Erreur.")
                self.log_write(f"Erreur : {e}")
                messagebox.showerror("Erreur", str(e))
            finally:
                self.downloading = False
                self.set_inputs_state(True)

        self.current_thread = threading.Thread(target=task, daemon=True)
        self.current_thread.start()

    class _YDLLogger:
        def __init__(self, app):
            self.app = app
        def debug(self, msg):
            if isinstance(msg, bytes):
                msg = msg.decode('utf-8', 'ignore')
            low = str(msg).lower()
            keys = ["downloading", "merging", "extracting", "destination",
                    "error", "warning", "age", "cookie", "sign in", "confirm", "dpapi", "decrypt"]
            if any(k in low for k in keys):
                self.app.log_write(msg.strip())
        def info(self, msg):
            self.debug(msg)
        def warning(self, msg):
            self.app.log_write("⚠️ " + str(msg).strip())
        def error(self, msg):
            self.app.log_write("❌ " + str(msg).strip())

if __name__ == "__main__":
    try:
        ensure_output_dir(DEFAULT_DIR)
    except Exception:
        pass
    app = DownloaderGUI()
    app.mainloop()

import os
import sys
import subprocess
import threading
import glob
import shutil
import tkinter as tk
from tkinter import filedialog, ttk, messagebox
from PIL import Image, ImageTk


def get_ffmpeg_path():
    """
    - En mode script normal : utilise 'ffmpeg' du système (Homebrew, etc.)
    - En mode app PyInstaller : utilise le binaire embarqué dans le bundle.
    """
    if getattr(sys, "frozen", False):
        # Exécutable PyInstaller → on va chercher ffmpeg dans le bundle
        base = sys._MEIPASS  # type: ignore[attr-defined]
        return os.path.join(base, "ffmpeg")
    else:
        # Mode script → on s'appuie sur le ffmpeg installé dans le PATH (Homebrew)
        return "ffmpeg"


class DelogoApp:
    def __init__(self, root):
        self.root = root
        self.root.title("LogoBuster by SilentForge v0.7")
        self.root.geometry("1000x700")

        self.source_dir = ""
        self.output_dir = ""
        # Liste de tuples : (chemin_absolu, chemin_relatif_depuis_source)
        self.video_files = []

        # Image & zoom/pan
        self.orig_image = None
        self.display_image = None
        self.tk_image = None
        self.zoom = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self.rect_id = None

        # Region dans les coordonnées originales (x, y, w, h)
        self.region = None

        # États pour dessin / pan
        self.drawing = False
        self.start_x = None
        self.start_y = None
        self.space_pressed = False
        self.panning = False
        self.pan_last_x = None
        self.pan_last_y = None

        # États pour batch / stop
        self.stop_requested = False
        self.current_process = None

        # UI haut
        top_frame = ttk.Frame(root, padding=10)
        top_frame.pack(side=tk.TOP, fill=tk.X)

        self.src_label = ttk.Label(top_frame, text="Dossier source : (non sélectionné)")
        self.src_label.pack(anchor="w")

        self.out_label = ttk.Label(top_frame, text="Dossier sortie : (non sélectionné)")
        self.out_label.pack(anchor="w", pady=(5, 0))

        btn_frame = ttk.Frame(top_frame)
        btn_frame.pack(fill=tk.X, pady=10)

        ttk.Button(btn_frame, text="Choisir dossier source", command=self.select_source).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Choisir dossier sortie", command=self.select_output).pack(side=tk.LEFT, padx=5)

        self.region_label = ttk.Label(top_frame, text="Zone : non définie")
        self.region_label.pack(anchor="w", pady=(5, 0))

        # Zone de preview
        self.canvas_frame = ttk.Frame(root)
        self.canvas_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.canvas = tk.Canvas(self.canvas_frame, bg="black")
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Label zoom dans un coin
        self.zoom_label = ttk.Label(self.canvas_frame, text="Zoom : 100 %")
        self.zoom_label.place(relx=1.0, rely=0.0, anchor="ne", x=-10, y=10)

        # Bind souris pour dessin & pan
        self.canvas.bind("<ButtonPress-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)

        # Zoom à la molette (Mac/Windows/Linux)
        self.canvas.bind("<MouseWheel>", self.on_mouse_wheel)
        self.canvas.bind("<Button-4>", self.on_mouse_wheel_linux)
        self.canvas.bind("<Button-5>", self.on_mouse_wheel_linux)

        # Espace = main (pan)
        root.bind_all("<KeyPress-space>", self.on_space_down)
        root.bind_all("<KeyRelease-space>", self.on_space_up)

        # Bas de fenêtre : statut + barres de progression
        bottom = ttk.Frame(root, padding=10)
        bottom.pack(side=tk.BOTTOM, fill=tk.X)

        self.status_label = ttk.Label(bottom, text="En attente.")
        self.status_label.pack(anchor="w")

        self.video_progress = ttk.Progressbar(bottom, orient="horizontal", length=400, mode="indeterminate")
        self.video_progress.pack(pady=5, fill=tk.X)

        self.global_progress = ttk.Progressbar(bottom, orient="horizontal", length=400, mode="determinate")
        self.global_progress.pack(pady=5, fill=tk.X)

        # Ligne de boutons Start / Stop
        buttons_frame = ttk.Frame(bottom)
        buttons_frame.pack(pady=5, anchor="w")

        self.start_btn = ttk.Button(buttons_frame, text="Lancer le traitement", command=self.start_batch)
        self.start_btn.pack(side=tk.LEFT, padx=(0, 10))

        self.stop_btn = ttk.Button(buttons_frame, text="Stop", command=self.stop_batch, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT)

        # Info ffmpeg
        if getattr(sys, "frozen", False):
            ff = get_ffmpeg_path()
            if not os.path.exists(ff):
                messagebox.showerror(
                    "Erreur ffmpeg",
                    f"Le binaire ffmpeg est introuvable à l’emplacement prévu :\n{ff}\n\n"
                    "Assure-toi qu’il est bien à côté de l’application."
                )
            else:
                self.status_label.config(text="Prêt. ffmpeg embarqué détecté.")
        else:
            self.status_label.config(text="Prêt. ffmpeg système (Homebrew).")

    # ---------- Gestion des dossiers ----------

    def select_source(self):
        directory = filedialog.askdirectory(title="Choisir le dossier des vidéos à nettoyer")
        if directory:
            directory = os.path.abspath(directory)
            self.source_dir = directory if directory.endswith(os.sep) else directory + os.sep
            self.src_label.config(text=f"Dossier source : {self.source_dir}")
            self.scan_videos()
            self.load_first_frame(auto=True)

    def select_output(self):
        directory = filedialog.askdirectory(title="Choisir le dossier de sortie (vidéos sans logo)")
        if not directory:
            return

        directory = os.path.abspath(directory)

        # sécurité : dossier sortie != dossier source
        if self.source_dir and os.path.normcase(directory) == os.path.normcase(self.source_dir.rstrip(os.sep)):
            messagebox.showerror(
                "Erreur",
                "Le dossier de sortie ne peut pas être le même que le dossier source."
            )
            return

        # avertir si dossier non vide → on propose de TOUT VIDER
        if os.path.exists(directory) and os.listdir(directory):
            confirm = messagebox.askyesno(
                "Vider le dossier de sortie ?",
                "Attention : tout le contenu du dossier de sortie sera SUPPRIMÉ avant le traitement.\n\n"
                "Continuer ?"
            )
            if not confirm:
                return

            # on vide le contenu du dossier de sortie (mais on garde le dossier lui-même)
            for name in os.listdir(directory):
                path = os.path.join(directory, name)
                try:
                    if os.path.isfile(path) or os.path.islink(path):
                        os.unlink(path)
                    elif os.path.isdir(path):
                        shutil.rmtree(path)
                except Exception as e:
                    messagebox.showerror(
                        "Erreur",
                        f"Impossible de supprimer '{path}' dans le dossier de sortie.\n{e}"
                    )
                    return

        self.output_dir = directory if directory.endswith(os.sep) else directory + os.sep
        self.out_label.config(text=f"Dossier sortie : {self.output_dir}")
        self.status_label.config(text="Dossier de sortie prêt (arborescence miroir du source).")

    def scan_videos(self):
        """Parcourt récursivement le dossier source et collecte toutes les vidéos, avec leur chemin relatif."""
        self.video_files = []
        if not self.source_dir:
            return

        exts = {".mp4", ".mov", ".mkv", ".avi"}
        base = self.source_dir

        for root_dir, _, files in os.walk(base):
            for fname in files:
                ext = os.path.splitext(fname)[1].lower()
                if ext in exts:
                    full_path = os.path.join(root_dir, fname)
                    rel_path = os.path.relpath(full_path, base)
                    self.video_files.append((full_path, rel_path))

        self.video_files.sort(key=lambda t: t[0].lower())
        self.status_label.config(text=f"{len(self.video_files)} vidéo(s) détectée(s) (sous-dossiers inclus).")

    # ---------- Chargement de la première frame ----------

    def load_first_frame(self, auto=False):
        if not self.video_files:
            self.scan_videos()
        if not self.video_files:
            if not auto:
                messagebox.showerror("Erreur", "Aucune vidéo trouvée dans le dossier source.")
            return

        first_video, _ = self.video_files[0]
        self.status_label.config(text=f"Extraction de la première image : {os.path.basename(first_video)}")

        temp_frame = os.path.join(os.path.dirname(first_video), "_delogo_preview_frame.jpg")
        cmd = [
            get_ffmpeg_path(), "-y",
            "-i", first_video,
            "-frames:v", "1",
            "-q:v", "2",
            temp_frame
        ]
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        except Exception as e:
            messagebox.showerror("Erreur", f"Impossible d'extraire une image.\n{e}")
            return

        try:
            img = Image.open(temp_frame)
        except Exception as e:
            messagebox.showerror("Erreur", f"Impossible de charger l'image extraite.\n{e}")
            return

        self.orig_image = img
        self.region = None
        self.rect_id = None

        # Initialiser zoom pour que l’image tienne dans le canvas
        self.canvas.update_idletasks()
        canvas_w = max(self.canvas.winfo_width(), 100)
        canvas_h = max(self.canvas.winfo_height(), 100)
        orig_w, orig_h = self.orig_image.size

        base_zoom = min(canvas_w / orig_w, canvas_h / orig_h, 1.0)
        if base_zoom <= 0:
            base_zoom = 1.0

        self.zoom = base_zoom

        new_w = int(orig_w * self.zoom)
        new_h = int(orig_h * self.zoom)
        self.offset_x = (canvas_w - new_w) // 2
        self.offset_y = (canvas_h - new_h) // 2

        self.redraw_image()
        self.status_label.config(text="Image chargée. Dessine la zone à effacer avec la souris.")

    # ---------- Redraw image & zoom label ----------

    def redraw_image(self):
        if self.orig_image is None:
            return

        self.canvas.update_idletasks()
        canvas_w = max(self.canvas.winfo_width(), 100)
        canvas_h = max(self.canvas.winfo_height(), 100)

        orig_w, orig_h = self.orig_image.size
        new_w = max(int(orig_w * self.zoom), 1)
        new_h = max(int(orig_h * self.zoom), 1)

        self.display_image = self.orig_image.resize((new_w, new_h), Image.LANCZOS)
        self.tk_image = ImageTk.PhotoImage(self.display_image)

        self.canvas.delete("all")
        self.canvas.create_image(self.offset_x, self.offset_y, image=self.tk_image, anchor="nw")

        # si une région est déjà définie, on redessine le rectangle par-dessus
        if self.region:
            x, y, w, h = self.region
            x1 = self.offset_x + x * self.zoom
            y1 = self.offset_y + y * self.zoom
            x2 = self.offset_x + (x + w) * self.zoom
            y2 = self.offset_y + (y + h) * self.zoom
            self.rect_id = self.canvas.create_rectangle(x1, y1, x2, y2, outline="red", width=2)

        self.update_zoom_label()

    def update_zoom_label(self):
        percent = int(self.zoom * 100)
        self.zoom_label.config(text=f"Zoom : {percent} %")

    # ---------- Gestion du zoom souris ----------

    def on_mouse_wheel(self, event):
        if self.orig_image is None:
            return

        delta = event.delta
        if delta > 0:
            factor = 1.1
        else:
            factor = 1 / 1.1

        new_zoom = self.zoom * factor
        new_zoom = max(0.1, min(new_zoom, 8.0))
        self.zoom = new_zoom
        self.redraw_image()

    def on_mouse_wheel_linux(self, event):
        if self.orig_image is None:
            return

        if event.num == 4:
            factor = 1.1
        else:
            factor = 1 / 1.1

        new_zoom = self.zoom * factor
        new_zoom = max(0.1, min(new_zoom, 8.0))
        self.zoom = new_zoom
        self.redraw_image()

    # ---------- Mode main (pan) via espace ----------

    def on_space_down(self, event):
        self.space_pressed = True
        self.canvas.config(cursor="hand2")
        return "break"  # évite d'activer un bouton avec espace

    def on_space_up(self, event):
        self.space_pressed = False
        self.panning = False
        self.pan_last_x = None
        self.pan_last_y = None
        self.canvas.config(cursor="")
        return "break"

    # ---------- Souris : dessin & pan ----------

    def on_mouse_down(self, event):
        if self.orig_image is None:
            return

        self.canvas.focus_set()

        if self.space_pressed:
            self.panning = True
            self.pan_last_x = event.x
            self.pan_last_y = event.y
        else:
            self.drawing = True
            self.start_x = event.x
            self.start_y = event.y
            if self.rect_id is not None:
                self.canvas.delete(self.rect_id)
                self.rect_id = None

    def on_mouse_drag(self, event):
        if self.orig_image is None:
            return

        if self.panning and self.space_pressed:
            dx = event.x - self.pan_last_x
            dy = event.y - self.pan_last_y
            self.pan_last_x = event.x
            self.pan_last_y = event.y

            self.offset_x += dx
            self.offset_y += dy
            self.redraw_image()
        elif self.drawing and not self.space_pressed:
            if self.rect_id is not None:
                self.canvas.delete(self.rect_id)
            self.rect_id = self.canvas.create_rectangle(
                self.start_x, self.start_y, event.x, event.y,
                outline="red", width=2
            )

    def on_mouse_up(self, event):
        if self.orig_image is None:
            return

        if self.panning and self.space_pressed:
            self.panning = False
            return

        if not self.drawing:
            return

        self.drawing = False

        end_x = event.x
        end_y = event.y

        x1 = min(self.start_x, end_x)
        y1 = min(self.start_y, end_y)
        x2 = max(self.start_x, end_x)
        y2 = max(self.start_y, end_y)

        if self.zoom <= 0:
            return

        img_x1 = (x1 - self.offset_x) / self.zoom
        img_y1 = (y1 - self.offset_y) / self.zoom
        img_x2 = (x2 - self.offset_x) / self.zoom
        img_y2 = (y2 - self.offset_y) / self.zoom

        x_orig = int(max(0, img_x1))
        y_orig = int(max(0, img_y1))
        w_orig = int(max(1, img_x2 - img_x1))
        h_orig = int(max(1, img_y2 - img_y1))

        self.region = (x_orig, y_orig, w_orig, h_orig)
        self.region_label.config(text=f"Zone : x={x_orig}, y={y_orig}, w={w_orig}, h={h_orig}")
        self.status_label.config(text="Zone définie. Clique sur 'Lancer le traitement' pour commencer.")

        self.redraw_image()

    # ---------- Batch FFmpeg ----------

    def start_batch(self):
        if not self.source_dir or not self.output_dir:
            messagebox.showerror("Erreur", "Choisis un dossier source et un dossier de sortie.")
            return
        if not self.video_files:
            self.scan_videos()
        if not self.video_files:
            messagebox.showerror("Erreur", "Aucune vidéo à traiter.")
            return
        if not self.region:
            messagebox.showerror("Erreur", "Définis d'abord une zone sur l'image.")
            return

        x, y, w, h = self.region
        confirm = messagebox.askyesno(
            "Confirmation",
            f"Traiter {len(self.video_files)} vidéo(s) (sous-dossiers inclus) avec la zone :\n"
            f"x={x}, y={y}, w={w}, h={h} ?\n\n"
            "L'arborescence sera reproduite dans le dossier de sortie."
        )
        if not confirm:
            return

        self.stop_requested = False
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.global_progress["value"] = 0
        self.global_progress["maximum"] = len(self.video_files)

        t = threading.Thread(target=self._run_batch_thread, daemon=True)
        t.start()

    def stop_batch(self):
        """Demande l'arrêt du traitement et tente de tuer le ffmpeg en cours."""
        if not self.stop_requested:
            self.stop_requested = True
            self._update_status("Arrêt demandé, fin du fichier courant...")
            proc = self.current_process
            if proc is not None:
                try:
                    proc.terminate()
                except Exception:
                    pass

    def _run_batch_thread(self):
        x, y, w, h = self.region
        total = len(self.video_files)

        for idx, (in_file, rel_path) in enumerate(self.video_files, start=1):
            if self.stop_requested:
                break

            out_file = os.path.join(self.output_dir, rel_path)
            out_dir = os.path.dirname(out_file)
            os.makedirs(out_dir, exist_ok=True)

            self._update_status(f"Traitement {idx}/{total} : {rel_path}")
            self._start_video_progress()

            cmd = [
                get_ffmpeg_path(), "-y",
                "-i", in_file,
                "-vf", f"delogo=x={x}:y={y}:w={w}:h={h}",
                "-c:a", "copy",
                out_file
            ]

            try:
                self.current_process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
                ret = self.current_process.wait()
                self.current_process = None

                if ret != 0 and not self.stop_requested:
                    self._update_status(f"Erreur sur {rel_path} (code {ret}).")
            except Exception as e:
                self.current_process = None
                if not self.stop_requested:
                    self._update_status(f"Erreur sur {rel_path} : {e}")
            finally:
                self._stop_video_progress()
                self._increment_global_progress()

            if self.stop_requested:
                break

        if self.stop_requested:
            self._update_status("⏹ Traitement interrompu par l'utilisateur.")
        else:
            self._update_status("✅ Traitement terminé.")

        self._end_batch_buttons()
        try:
            if not self.stop_requested:
                self.root.after(0, lambda: messagebox.showinfo("Terminé", "Toutes les vidéos ont été traitées."))
        except Exception:
            pass
        self.stop_requested = False

    # ---------- Helpers pour les barres de progression & boutons ----------

    def _update_status(self, text):
        self.root.after(0, lambda: self.status_label.config(text=text))

    def _start_video_progress(self):
        def start():
            self.video_progress.config(mode="indeterminate")
            self.video_progress.start(50)
        self.root.after(0, start)

    def _stop_video_progress(self):
        def stop():
            self.video_progress.stop()
            self.video_progress.config(mode="indeterminate")
        self.root.after(0, stop)

    def _increment_global_progress(self):
        def inc():
            self.global_progress["value"] += 1
        self.root.after(0, inc)

    def _end_batch_buttons(self):
        def reset_buttons():
            self.start_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)
        self.root.after(0, reset_buttons)


def main():
    root = tk.Tk()
    app = DelogoApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

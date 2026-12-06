import json
import base64
import io
import tkinter.font as tkfont
import socket
import threading
import tkinter as tk
from tkinter import messagebox, filedialog
from datetime import datetime
import os

# ==============================
# CHATTO VERSION
# ==============================
CHATTO_VERSION = "3.0.2"

try:
    from winotify import Notification
except ImportError:
    Notification = None

try:
    from PIL import Image, ImageOps, ImageDraw, ImageTk
except ImportError:
    Image = None
    ImageOps = None
    ImageDraw = None
    ImageTk = None

MAX_PROFILE_IMAGE_BYTES = 256 * 1024
PROFILE_IMAGE_SIZE = 256

import auth


SERVER_HOST = auth.SERVER_HOST
SERVER_PORT = auth.SERVER_PORT


SETTINGS_DIR = os.path.join(
    os.environ.get("APPDATA", os.path.expanduser("~")),
    "Chatto"
)

SETTINGS_FILE = os.path.join(
    SETTINGS_DIR,
    "settings.json"
)


BACKGROUNDS = {
    "Standard": "#e9e9e9",
    "Midnight": "#181818",
    "Ocean": "#142b45",
    "Forest": "#183b2b",
    "Sunset": "#493025",
    "Lavender": "#352747"
}


THEMES = {

    "light": {
        "bg": "#f0f0f0",
        "fg": "#202020",
        "entry": "#ffffff",
        "button": "#dddddd",
        "own": "#d9fdd3",
        "other": "#ffffff",
        "system": "#d9e8d5"
    },

    "dark": {
        "bg": "#202020",
        "fg": "#ffffff",
        "entry": "#303030",
        "button": "#404040",
        "own": "#005c4b",
        "other": "#303030",
        "system": "#303b36"
    }
}


class ChattoApp:

    def __init__(self, root):

        self.root = root

        self.root.title(f"Chatto {CHATTO_VERSION}")

        # Chatto-Fenstericon aus developer\launcher laden
        icon_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "launcher",
            "Chatto-Logo mit Sprachblasen.ico"
        )
        try:
            self.root.iconbitmap(icon_path)
        except tk.TclError as error:
            print(f"Chatto-Icon konnte nicht geladen werden: {error}")

        self.root.geometry("800x600")
        self.root.minsize(600, 450)

        self.username = None
        self.client = None
        self.connected = False

        self.session_id = 0
        self.send_lock = threading.Lock()
        self.online_users = []
        self.typing_users = set()
        self.typing_active = False
        self.typing_idle_job = None
        self.typing_animation_job = None
        self.typing_animation_step = 0
        self.online_list_frame = None
        self.online_count_label = None
        self.typing_label = None

        self.chat_canvas = None
        self.chat_frame = None
        self.canvas_window = None
        self.message_widgets = {}
        self.message_data = {}
        self.reply_to = None

        # Profilbilder werden vom Server geladen und für die Anzeige zwischengespeichert.
        self.profile_image_data = {}
        self.avatar_image_cache = {}
        self.profile_preview_widget = None
        self.profile_preview_parent = None
        self.reply_preview_frame = None
        self.reply_preview_label = None

        # Statusanzeige im Anmeldefenster
        self.server_status_monitor_id = 0
        self.server_status_job = None
        self.server_status_canvas = None
        self.server_status_dot = None

        self.settings = self.load_settings()

        self.apply_theme()

        self.show_login_screen()

        self.root.bind_all(
            "<MouseWheel>",
            self.mouse_scroll
        )

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self.close_app
        )

    # ---------------- SETTINGS ----------------

    def load_settings(self):

        os.makedirs(SETTINGS_DIR, exist_ok=True)

        defaults = {
            "dark_mode": False,
            "chat_background": "Standard"
        }

        try:

            with open(
                SETTINGS_FILE,
                "r",
                encoding="utf-8"
            ) as file:

                defaults.update(json.load(file))

        except (OSError, ValueError):
            pass

        if defaults["chat_background"] not in BACKGROUNDS:
            defaults["chat_background"] = "Standard"

        return defaults

    def save_settings(self):

        os.makedirs(SETTINGS_DIR, exist_ok=True)

        with open(
            SETTINGS_FILE,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                self.settings,
                file,
                indent=4,
                ensure_ascii=False
            )

    def apply_theme(self):

        self.dark_mode = self.settings["dark_mode"]

        self.theme = THEMES[
            "dark" if self.dark_mode else "light"
        ]

        self.root.configure(
            bg=self.theme["bg"]
        )

    def get_background(self):

        name = self.settings["chat_background"]

        if name != "Standard":
            return BACKGROUNDS[name]

        return self.theme["bg"]

    # ---------------- PROFILE PICTURES ----------------

    def get_avatar_photo(self, username, size):
        """Gibt ein rund zugeschnittenes Profilbild zurück oder None."""
        cache_key = (username, size)
        if cache_key in self.avatar_image_cache:
            return self.avatar_image_cache[cache_key]

        image_data = self.profile_image_data.get(username)
        if not image_data:
            return None

        try:
            if Image is not None and ImageTk is not None:
                source = Image.open(io.BytesIO(image_data))
                resampling = getattr(Image, "Resampling", Image)
                source = ImageOps.fit(
                    source.convert("RGB"),
                    (size, size),
                    method=resampling.LANCZOS
                )
                mask = Image.new("L", (size, size), 0)
                ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
                source = source.convert("RGBA")
                source.putalpha(mask)
                photo = ImageTk.PhotoImage(source, master=self.root)
            else:
                # PNG-Fallback für Umgebungen ohne Pillow.
                photo = tk.PhotoImage(
                    data=base64.b64encode(image_data).decode("ascii"),
                    master=self.root
                )
                factor = max(1, round(PROFILE_IMAGE_SIZE / size))
                photo = photo.subsample(factor, factor)

            self.avatar_image_cache[cache_key] = photo
            return photo
        except Exception as error:
            print(f"Profilbild von {username} konnte nicht geladen werden: {error}")
            return None

    def create_avatar_widget(self, parent, username, size, background):
        """Erstellt ein rundes Profilbild oder die graue Standard-Silhouette."""
        photo = self.get_avatar_photo(username, size)
        if photo is not None:
            return tk.Label(
                parent, image=photo, bg=background, bd=0,
                highlightthickness=0, width=size, height=size
            )

        avatar = tk.Canvas(
            parent, width=size, height=size, bg=background,
            highlightthickness=0, bd=0
        )
        avatar.create_oval(1, 1, size - 1, size - 1, fill="#d5d5d5", outline="#d5d5d5")
        # Kopf und Schultern der grauen Standard-Person.
        avatar.create_oval(
            size * 0.37, size * 0.19, size * 0.63, size * 0.48,
            fill="#888888", outline="#888888"
        )
        avatar.create_oval(
            size * 0.19, size * 0.53, size * 0.81, size * 1.08,
            fill="#888888", outline="#888888"
        )
        return avatar

    def apply_profile_update(self, username, encoded_image):
        """Übernimmt ein Profilbild-Update, das der Server verteilt hat."""
        try:
            if encoded_image:
                image_data = base64.b64decode(encoded_image, validate=True)
                if len(image_data) > MAX_PROFILE_IMAGE_BYTES:
                    raise ValueError("Profilbild ist zu groß.")
                if not image_data.startswith(b"\xff\xd8\xff"):
                    raise ValueError("Ungültiges Profilbildformat.")
                self.profile_image_data[username] = image_data
            else:
                self.profile_image_data.pop(username, None)

            self.avatar_image_cache = {
                key: value for key, value in self.avatar_image_cache.items()
                if key[0] != username
            }
        except (ValueError, base64.binascii.Error) as error:
            print(f"Profilbild-Update für {username} ungültig: {error}")
            return

        if self.online_list_frame and self.online_list_frame.winfo_exists():
            self.update_online_list(self.online_users)
        self.refresh_message_avatars()
        self.update_profile_preview()

    def refresh_message_avatars(self):
        """Aktualisiert nur die Avatare; Nachrichten und Systemmeldungen bleiben stehen."""
        for message_id, row in list(self.message_widgets.items()):
            info = self.message_data.get(message_id)
            if not info or not row.winfo_exists():
                continue

            old_avatar = getattr(row, "_chatto_avatar_widget", None)
            if old_avatar is None or not old_avatar.winfo_exists():
                continue

            try:
                pack_options = old_avatar.pack_info()
                old_avatar.destroy()
                new_avatar = self.create_avatar_widget(
                    row,
                    info.get("username", "Unbekannt"),
                    34,
                    self.get_background()
                )
                new_avatar.pack(**pack_options)
                row._chatto_avatar_widget = new_avatar
            except tk.TclError:
                continue

    def update_profile_preview(self):
        if not self.profile_preview_parent:
            return
        if self.profile_preview_widget is not None:
            try:
                self.profile_preview_widget.destroy()
            except tk.TclError:
                pass
        self.profile_preview_widget = self.create_avatar_widget(
            self.profile_preview_parent, self.username or "", 72, self.theme["bg"]
        )
        self.profile_preview_widget.pack(pady=5)

    def upload_profile_picture(self, parent_window):
        if not self.connected or not self.username:
            messagebox.showinfo(
                "Profilbild", "Bitte melde dich zuerst an, um ein Profilbild hochzuladen.",
                parent=parent_window
            )
            return

        if Image is None:
            messagebox.showerror(
                "Pillow fehlt",
                "Für Profilbilder wird Pillow benötigt. Installiere es mit:\n\npy -m pip install pillow",
                parent=parent_window
            )
            return

        filename = filedialog.askopenfilename(
            parent=parent_window,
            title="Profilbild auswählen",
            filetypes=[
                ("Bilddateien", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"),
                ("Alle Dateien", "*.*")
            ]
        )
        if not filename:
            return

        try:
            with Image.open(filename) as source:
                source = ImageOps.exif_transpose(source)
                if source.width * source.height > 25_000_000:
                    raise ValueError("Das Bild ist zu groß. Bitte wähle ein kleineres Bild.")
                resampling = getattr(Image, "Resampling", Image)
                source = ImageOps.fit(
                    source.convert("RGB"),
                    (PROFILE_IMAGE_SIZE, PROFILE_IMAGE_SIZE),
                    method=resampling.LANCZOS
                )
                output = io.BytesIO()
                source.save(output, format="JPEG", quality=82, optimize=True)
                image_data = output.getvalue()

            if len(image_data) > MAX_PROFILE_IMAGE_BYTES:
                raise ValueError("Das Profilbild ist zu groß. Bitte wähle ein anderes Bild.")

            payload = {
                "type": "profile_upload",
                "image_data": base64.b64encode(image_data).decode("ascii")
            }
            if not self.send_packet(payload):
                raise OSError("Das Profilbild konnte nicht an den Server gesendet werden.")

            messagebox.showinfo(
                "Profilbild", "Dein Profilbild wird hochgeladen.", parent=parent_window
            )
        except (OSError, ValueError) as error:
            messagebox.showerror("Profilbild", str(error), parent=parent_window)

    def remove_profile_picture(self, parent_window):
        if not self.connected:
            messagebox.showinfo(
                "Profilbild", "Bitte melde dich zuerst an.", parent=parent_window
            )
            return

        if not messagebox.askyesno(
            "Profilbild entfernen",
            "Möchtest du dein Profilbild wirklich entfernen?",
            parent=parent_window
        ):
            return

        if not self.send_packet({"type": "profile_remove"}):
            messagebox.showerror(
                "Profilbild", "Das Profilbild konnte nicht entfernt werden.",
                parent=parent_window
            )

    # ---------------- SCREEN ----------------

    def clear_screen(self):

        self.stop_server_status_monitor()

        for widget in self.root.winfo_children():
            widget.destroy()

        self.chat_canvas = None
        self.chat_frame = None
        self.canvas_window = None
        self.message_widgets = {}
        self.message_data = {}
        self.reply_preview_frame = None
        self.reply_preview_label = None
        self.reply_to = None

    def start_server_status_monitor(self):
        """Prüft regelmäßig im Hintergrund, ob der Chatto-Server erreichbar ist."""
        self.server_status_monitor_id += 1
        monitor_id = self.server_status_monitor_id
        self.check_server_status(monitor_id)

    def stop_server_status_monitor(self):
        """Beendet den Statusmonitor, wenn das Anmeldefenster geschlossen wird."""
        self.server_status_monitor_id += 1

        if self.server_status_job is not None:
            try:
                self.root.after_cancel(self.server_status_job)
            except tk.TclError:
                pass
            self.server_status_job = None

        self.server_status_canvas = None
        self.server_status_dot = None

    def check_server_status(self, monitor_id):
        if monitor_id != self.server_status_monitor_id:
            return

        if self.server_status_canvas is None:
            return

        def probe_server():
            active = False
            try:
                with socket.create_connection(
                    (SERVER_HOST, SERVER_PORT),
                    timeout=2
                ):
                    active = True
            except OSError:
                active = False

            try:
                self.root.after(
                    0,
                    lambda state=active, mid=monitor_id:
                    self.update_server_status(state, mid)
                )
            except tk.TclError:
                pass

        threading.Thread(target=probe_server, daemon=True).start()

        # Alle 8 Sekunden erneut prüfen, ohne die GUI zu blockieren.
        self.server_status_job = self.root.after(
            8000,
            lambda mid=monitor_id: self.check_server_status(mid)
        )

    def update_server_status(self, active, monitor_id):
        if monitor_id != self.server_status_monitor_id:
            return

        if self.server_status_canvas is None or self.server_status_dot is None:
            return

        color = "#2ecc71" if active else "#888888"
        try:
            self.server_status_canvas.itemconfigure(
                self.server_status_dot,
                fill=color,
                outline=color
            )
        except tk.TclError:
            pass

    # ---------------- LOGIN ----------------

    def show_login_screen(self):

        self.clear_screen()

        self.root.geometry("700x500")

        box = tk.Frame(
            self.root,
            padx=30,
            pady=20,
            bg=self.theme["bg"]
        )

        box.pack(expand=True)

        tk.Label(
            box,
            text="Chatto",
            font=("Arial", 28, "bold"),
            bg=self.theme["bg"],
            fg=self.theme["fg"]
        ).pack(pady=(0, 20))

        tk.Label(
            box,
            text="Benutzername",
            bg=self.theme["bg"],
            fg=self.theme["fg"]
        ).pack(anchor="w")

        self.username_entry = tk.Entry(
            box,
            width=32
        )

        self.username_entry.pack(
            pady=(4, 12)
        )

        tk.Label(
            box,
            text="Passwort",
            bg=self.theme["bg"],
            fg=self.theme["fg"]
        ).pack(anchor="w")

        self.password_entry = tk.Entry(
            box,
            width=32,
            show="*"
        )

        self.password_entry.pack(
            pady=(4, 15)
        )

        tk.Button(
            box,
            text="Anmelden",
            width=25,
            command=self.login
        ).pack(pady=4)

        tk.Button(
            box,
            text="Konto erstellen",
            width=25,
            command=self.register
        ).pack(pady=4)

        tk.Button(
            box,
            text="Konto löschen",
            width=25,
            command=self.delete_account
        ).pack(pady=4)

        tk.Button(
            box,
            text="🔑 Passwort ändern",
            width=25,
            command=self.open_change_password
        ).pack(pady=4)

        tk.Button(
            box,
            text="⚙ Einstellungen",
            width=25,
            command=self.open_settings
        ).pack(pady=4)

        server_line = tk.Frame(
            box,
            bg=self.theme["bg"]
        )
        server_line.pack(pady=15)

        self.server_status_canvas = tk.Canvas(
            server_line,
            width=14,
            height=14,
            bg=self.theme["bg"],
            highlightthickness=0
        )
        self.server_status_canvas.pack(side="left", padx=(0, 7))
        self.server_status_dot = self.server_status_canvas.create_oval(
            2, 2, 12, 12,
            fill="#888888",
            outline="#888888"
        )

        tk.Label(
            server_line,
            text=f"Chatto Online – {SERVER_HOST}",
            fg="gray",
            bg=self.theme["bg"]
        ).pack(side="left")

        self.start_server_status_monitor()

        # Versionsanzeige nur im Anmeldefenster rechts unten.
        tk.Label(
            self.root,
            text=f"Version {CHATTO_VERSION}",
            font=("Arial", 9),
            bg=self.theme["bg"],
            fg="#888888"
        ).place(relx=1.0, rely=1.0, x=-12, y=-10, anchor="se")

        self.username_entry.focus_set()

    # ---------------- ACCOUNT ----------------

    def register(self):

        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        if not username or not password:

            messagebox.showerror(
                "Fehler",
                "Bitte Benutzername und Passwort eingeben."
            )

            return

        try:

            with socket.create_connection(
                (SERVER_HOST, SERVER_PORT),
                timeout=10
            ) as conn:

                file = conn.makefile("rb")

                payload = {
                    "action": "register",
                    "username": username,
                    "password": password
                }

                conn.sendall(
                    (json.dumps(payload) + "\n").encode("utf-8")
                )

                response_line = file.readline(10000)

                if not response_line:
                    raise ConnectionError("Keine Serverantwort.")

                response = json.loads(
                    response_line.decode("utf-8")
                )

            (messagebox.showinfo if response["ok"] else messagebox.showerror)(
                "Konto erstellen",
                response["message"]
            )

        except (OSError, ValueError, KeyError) as error:

            messagebox.showerror(
                "Fehler",
                str(error)
            )

    def delete_account(self):

        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        if not username or not password:

            messagebox.showerror(
                "Fehler",
                "Bitte Benutzername und Passwort eingeben."
            )

            return

        if not messagebox.askyesno(
            "Konto löschen",
            f"Möchtest du '{username}' wirklich dauerhaft löschen?"
        ):
            return

        try:

            with socket.create_connection(
                (SERVER_HOST, SERVER_PORT),
                timeout=10
            ) as conn:

                file = conn.makefile("rb")

                payload = {
                    "action": "delete",
                    "username": username,
                    "password": password
                }

                conn.sendall(
                    (json.dumps(payload) + "\n").encode("utf-8")
                )

                response_line = file.readline(10000)

                if not response_line:
                    raise ConnectionError("Keine Serverantwort.")

                response = json.loads(
                    response_line.decode("utf-8")
                )

            (messagebox.showinfo if response["ok"] else messagebox.showerror)(
                "Konto löschen",
                response["message"]
            )

        except (OSError, ValueError, KeyError) as error:

            messagebox.showerror(
                "Fehler",
                str(error)
            )

    def open_change_password(self):
        window = tk.Toplevel(self.root)
        window.title("Chatto – Passwort ändern")
        window.geometry("390x390")
        window.resizable(False, False)
        window.configure(bg=self.theme["bg"])
        window.transient(self.root)
        window.grab_set()

        box = tk.Frame(
            window,
            padx=28,
            pady=20,
            bg=self.theme["bg"]
        )
        box.pack(fill="both", expand=True)

        tk.Label(
            box,
            text="Passwort ändern",
            font=("Arial", 19, "bold"),
            bg=self.theme["bg"],
            fg=self.theme["fg"]
        ).pack(pady=(0, 18))

        fields = {}

        field_specs = [
            ("Benutzername", "username", False),
            ("Altes Passwort", "old_password", True),
            ("Neues Passwort", "new_password", True),
            ("Neues Passwort bestätigen", "confirm_password", True)
        ]

        for label_text, key, is_password in field_specs:
            tk.Label(
                box,
                text=label_text,
                bg=self.theme["bg"],
                fg=self.theme["fg"]
            ).pack(anchor="w")

            entry = tk.Entry(
                box,
                width=34,
                show="*" if is_password else ""
            )
            entry.pack(fill="x", pady=(3, 10))
            fields[key] = entry

        # Den Benutzernamen übernehmen, falls er bereits eingetragen ist.
        current_username = self.username_entry.get().strip()
        fields["username"].insert(0, current_username)

        def submit_change():
            username = fields["username"].get().strip()
            old_password = fields["old_password"].get()
            new_password = fields["new_password"].get()
            confirm_password = fields["confirm_password"].get()

            if not all((username, old_password, new_password, confirm_password)):
                messagebox.showerror(
                    "Fehler",
                    "Bitte fülle alle Felder aus.",
                    parent=window
                )
                return

            if new_password != confirm_password:
                messagebox.showerror(
                    "Fehler",
                    "Die neuen Passwörter stimmen nicht überein.",
                    parent=window
                )
                fields["new_password"].delete(0, tk.END)
                fields["confirm_password"].delete(0, tk.END)
                fields["new_password"].focus_set()
                return

            if len(new_password) < 5:
                messagebox.showerror(
                    "Fehler",
                    "Das neue Passwort muss mindestens 5 Zeichen lang sein.",
                    parent=window
                )
                return

            try:
                with socket.create_connection(
                    (SERVER_HOST, SERVER_PORT),
                    timeout=10
                ) as conn:
                    file = conn.makefile("rb")

                    payload = {
                        "action": "change_password",
                        "username": username,
                        "password": old_password,
                        "new_password": new_password
                    }

                    conn.sendall(
                        (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
                    )

                    response_line = file.readline(10000)

                    if not response_line:
                        raise ConnectionError("Keine Serverantwort.")

                    response = json.loads(
                        response_line.decode("utf-8")
                    )

                if response.get("ok"):
                    messagebox.showinfo(
                        "Passwort geändert",
                        response.get("message", "Dein Passwort wurde geändert."),
                        parent=window
                    )
                    window.destroy()
                    self.password_entry.delete(0, tk.END)
                else:
                    messagebox.showerror(
                        "Passwortänderung fehlgeschlagen",
                        response.get("message", "Das Passwort konnte nicht geändert werden."),
                        parent=window
                    )

            except (OSError, ValueError, KeyError) as error:
                messagebox.showerror(
                    "Verbindungsfehler",
                    str(error),
                    parent=window
                )

        tk.Button(
            box,
            text="Passwort ändern",
            width=25,
            command=submit_change
        ).pack(pady=(8, 0))

        fields["username"].focus_set()

    # ---------------- LOGIN CONNECTION ----------------

    def login(self):

        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        if not username or not password:

            messagebox.showerror(
                "Fehler",
                "Bitte Benutzername und Passwort eingeben."
            )

            return

        try:

            self.client = socket.create_connection(
                (SERVER_HOST, SERVER_PORT),
                timeout=10
            )

            self.client.settimeout(None)

            payload = {
                "action": "login",
                "username": username,
                "password": password
            }

            self.client.sendall(
                (json.dumps(payload) + "\n").encode("utf-8")
            )

            file = self.client.makefile("rb")

            line = file.readline(10000)

            if not line:
                raise ConnectionError("Keine Serverantwort.")

            response = json.loads(
                line.decode("utf-8")
            )

            if not response.get("ok"):

                self.client.close()
                self.client = None

                messagebox.showerror(
                    "Anmeldung fehlgeschlagen",
                    response.get("message", "Fehler")
                )

                return

            self.username = response["username"]
            self.connected = True
            self.profile_image_data.clear()
            self.avatar_image_cache.clear()

            self.session_id += 1

            current_session = self.session_id

            self.show_chat_screen()

            threading.Thread(
                target=self.receive_messages,
                args=(file, current_session),
                daemon=True
            ).start()

        except (OSError, ValueError, KeyError) as error:

            if self.client:

                self.client.close()
                self.client = None

            messagebox.showerror(
                "Verbindungsfehler",
                str(error)
            )

    # ---------------- CHAT SCREEN ----------------

    def show_chat_screen(self):

        self.clear_screen()

        self.root.geometry("850x650")

        header = tk.Frame(
            self.root,
            bg=self.theme["bg"],
            padx=15,
            pady=12
        )

        header.pack(fill="x")

        tk.Label(
            header,
            text=f"Chatto  |  {self.username}",
            font=("Arial", 15, "bold"),
            bg=self.theme["bg"],
            fg=self.theme["fg"]
        ).pack(side="left")

        tk.Button(
            header,
            text="⚙",
            command=self.open_settings
        ).pack(side="right", padx=5)

        tk.Button(
            header,
            text="Abmelden",
            command=self.logout,
            bg="#c0392b",
            fg="white"
        ).pack(side="right")

        # Hauptbereich: Chat links, Online-Liste rechts
        main_area = tk.Frame(
            self.root,
            bg=self.theme["bg"]
        )
        main_area.pack(fill="both", expand=True, padx=10, pady=5)

        chat_container = tk.Frame(
            main_area,
            bg=self.get_background()
        )
        chat_container.pack(side="left", fill="both", expand=True)

        # Online-Seitenleiste
        sidebar = tk.Frame(
            main_area,
            bg=self.theme["bg"],
            width=185,
            padx=10,
            pady=10,
            highlightthickness=1,
            highlightbackground="#777777"
        )
        sidebar.pack(side="right", fill="y", padx=(8, 0))
        sidebar.pack_propagate(False)

        tk.Label(
            sidebar,
            text="Benutzer",
            font=("Arial", 12, "bold"),
            bg=self.theme["bg"],
            fg=self.theme["fg"]
        ).pack(anchor="w", pady=(0, 3))

        self.online_count_label = tk.Label(
            sidebar,
            text="0 online",
            font=("Arial", 9),
            bg=self.theme["bg"],
            fg="#888888"
        )
        self.online_count_label.pack(anchor="w", pady=(0, 10))

        self.online_list_frame = tk.Frame(
            sidebar,
            bg=self.theme["bg"]
        )
        self.online_list_frame.pack(fill="both", expand=True)

        self.update_online_list([])

        self.chat_canvas = tk.Canvas(
            chat_container,
            bg=self.get_background(),
            highlightthickness=0
        )

        scrollbar = tk.Scrollbar(
            chat_container,
            orient="vertical",
            command=self.chat_canvas.yview
        )

        self.chat_canvas.configure(
            yscrollcommand=scrollbar.set
        )

        scrollbar.pack(side="right", fill="y")
        self.chat_canvas.pack(side="left", fill="both", expand=True)

        self.chat_frame = tk.Frame(
            self.chat_canvas,
            bg=self.get_background()
        )

        self.canvas_window = self.chat_canvas.create_window(
            (0, 0),
            window=self.chat_frame,
            anchor="nw"
        )

        self.chat_frame.bind(
            "<Configure>",
            self.update_scroll
        )

        self.chat_canvas.bind(
            "<Configure>",
            self.resize_chat
        )

        # Eingabebereich

        bottom = tk.Frame(
            self.root,
            bg=self.theme["bg"],
            padx=10,
            pady=12
        )

        bottom.pack(fill="x")

        self.reply_preview_frame = tk.Frame(
            bottom,
            bg=self.theme["button"],
            padx=8,
            pady=5
        )
        self.reply_preview_label = tk.Label(
            self.reply_preview_frame,
            text="",
            font=("Arial", 9),
            bg=self.theme["button"],
            fg=self.theme["fg"],
            anchor="w"
        )
        self.reply_preview_label.pack(
            side="left",
            fill="x",
            expand=True
        )
        tk.Button(
            self.reply_preview_frame,
            text="×",
            width=2,
            command=self.cancel_reply
        ).pack(side="right", padx=(6, 0))

        self.typing_label = tk.Label(
            bottom,
            text="",
            font=("Arial", 9, "italic"),
            bg=self.theme["bg"],
            fg="#888888",
            anchor="w"
        )
        self.typing_label.pack(fill="x", pady=(0, 5))

        self.message_entry = tk.Entry(
            bottom,
            font=("Arial", 12),
            bg=self.theme["entry"],
            fg=self.theme["fg"],
            insertbackground=self.theme["fg"]
        )

        self.message_entry.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(0, 8),
            ipady=7
        )

        self.message_entry.bind(
            "<Return>",
            lambda event: self.send_message()
        )
        self.message_entry.bind(
            "<KeyRelease>",
            self.on_message_typing
        )

        tk.Button(
            bottom,
            text="Senden",
            command=self.send_message
        ).pack(side="right")

        self.message_entry.focus_set()

    # ---------------- ONLINE-STATUS & SCHREIBANIMATION ----------------

    def send_packet(self, payload):
        if not self.connected or not self.client:
            return False

        try:
            packet = (
                json.dumps(payload, ensure_ascii=False) + "\n"
            ).encode("utf-8")

            with self.send_lock:
                self.client.sendall(packet)

            return True
        except OSError:
            return False

    def update_online_list(self, users):
        self.online_users = sorted(set(users), key=str.lower)

        if not self.online_list_frame or not self.online_list_frame.winfo_exists():
            return

        for widget in self.online_list_frame.winfo_children():
            widget.destroy()

        if self.online_count_label and self.online_count_label.winfo_exists():
            count = len(self.online_users)
            self.online_count_label.config(
                text=f"{count} online"
            )

        for user in self.online_users:
            row = tk.Frame(
                self.online_list_frame,
                bg=self.theme["bg"]
            )
            row.pack(fill="x", pady=3)

            avatar = self.create_avatar_widget(
                row, user, 26, self.theme["bg"]
            )
            avatar.pack(side="left", padx=(0, 6))

            tk.Label(
                row,
                text="●",
                font=("Arial", 10),
                fg="#2ecc71",
                bg=self.theme["bg"]
            ).pack(side="left", padx=(0, 7))

            display_name = user
            if user == self.username:
                display_name += " (Du)"

            tk.Label(
                row,
                text=display_name,
                font=("Arial", 9),
                fg=self.theme["fg"],
                bg=self.theme["bg"],
                anchor="w"
            ).pack(side="left", fill="x", expand=True)

    def on_message_typing(self, event=None):
        if not self.connected:
            return

        has_text = bool(self.message_entry.get().strip())

        if has_text and not self.typing_active:
            self.typing_active = True
            self.send_packet({
                "type": "typing",
                "active": True
            })

        if self.typing_idle_job:
            self.root.after_cancel(self.typing_idle_job)
            self.typing_idle_job = None

        if has_text:
            self.typing_idle_job = self.root.after(
                1200,
                self.stop_typing
            )
        else:
            self.stop_typing()

    def stop_typing(self):
        if self.typing_idle_job:
            try:
                self.root.after_cancel(self.typing_idle_job)
            except tk.TclError:
                pass
            self.typing_idle_job = None

        if self.typing_active:
            self.typing_active = False
            self.send_packet({
                "type": "typing",
                "active": False
            })

    def set_user_typing(self, username, active):
        if username == self.username:
            return

        if active:
            self.typing_users.add(username)
        else:
            self.typing_users.discard(username)

        self.typing_animation_step = 0

        if self.typing_animation_job:
            try:
                self.root.after_cancel(self.typing_animation_job)
            except tk.TclError:
                pass
            self.typing_animation_job = None

        if self.typing_users:
            self.animate_typing()
        else:
            if self.typing_animation_job:
                self.root.after_cancel(self.typing_animation_job)
                self.typing_animation_job = None

            if self.typing_label and self.typing_label.winfo_exists():
                self.typing_label.config(text="")

    def animate_typing(self):
        if not self.typing_label or not self.typing_label.winfo_exists():
            return

        users = sorted(self.typing_users, key=str.lower)
        if not users:
            self.typing_label.config(text="")
            return

        names = ", ".join(users[:2])
        if len(users) > 2:
            names += f" und {len(users) - 2} weitere"

        dots = "." * (self.typing_animation_step % 3 + 1)
        verb = "schreibt" if len(users) == 1 else "schreiben"

        self.typing_label.config(
            text=f"{names} {verb}{dots}"
        )

        self.typing_animation_step += 1
        self.typing_animation_job = self.root.after(
            450,
            self.animate_typing
        )

    # ---------------- SCROLLING ----------------

    def update_scroll(self, event=None):

        if self.chat_canvas:

            self.chat_canvas.configure(
                scrollregion=self.chat_canvas.bbox("all")
            )

            self.chat_canvas.yview_moveto(1)

    def resize_chat(self, event):

        if self.chat_canvas and self.canvas_window:

            self.chat_canvas.itemconfigure(
                self.canvas_window,
                width=event.width
            )

    def mouse_scroll(self, event):

        if self.chat_canvas:

            self.chat_canvas.yview_scroll(
                int(-event.delta / 120),
                "units"
            )

    # ---------------- MESSAGE BUBBLES ----------------

    def add_message(
        self,
        username,
        message,
        timestamp=None,
        server_message_id=None,
        reply_to=None
    ):

        if not self.chat_frame:
            return

        if timestamp is None:
            timestamp = datetime.now().strftime("%H:%M")

        own_message = username == self.username
        background = self.get_background()

        bubble_color = (
            self.theme["own"]
            if own_message
            else self.theme["other"]
        )

        row = tk.Frame(
            self.chat_frame,
            bg=background
        )
        row.pack(fill="x", padx=12, pady=4)

        name_font = tkfont.Font(
            family="Arial",
            size=9,
            weight="bold"
        )
        message_font = tkfont.Font(
            family="Arial",
            size=11
        )
        quote_font = tkfont.Font(
            family="Arial",
            size=8,
            slant="italic"
        )
        time_font = tkfont.Font(
            family="Arial",
            size=8
        )

        bubble = tk.Canvas(
            row,
            width=450,
            height=180,
            bg=background,
            highlightthickness=0,
            bd=0
        )

        name_id = bubble.create_text(
            10, 6,
            text=username,
            font=name_font,
            anchor="nw"
        )

        bubble.update_idletasks()
        name_box = bubble.bbox(name_id)
        name_height = name_box[3] - name_box[1]
        name_width = name_box[2] - name_box[0]

        content_top = 6 + name_height + 5
        quote_id = None
        quote_height = 0
        quote_width = 0
        quote_display = ""

        if isinstance(reply_to, dict):
            quoted_username = str(reply_to.get("username", "Unbekannt"))
            quoted_text = str(reply_to.get("text", "")).replace("\n", " ")
            if len(quoted_text) > 140:
                quoted_text = quoted_text[:137] + "..."
            quote_display = f"↪ {quoted_username}: {quoted_text}"

            quote_id = bubble.create_text(
                18,
                content_top,
                text=quote_display,
                font=quote_font,
                width=390,
                justify="left",
                anchor="nw"
            )
            bubble.update_idletasks()
            quote_box = bubble.bbox(quote_id)
            quote_height = quote_box[3] - quote_box[1]
            quote_width = quote_box[2] - quote_box[0]
            content_top += quote_height + 8

        message_text_id = bubble.create_text(
            10,
            content_top,
            text=message,
            font=message_font,
            width=400,
            justify="left",
            anchor="nw"
        )
        time_id = bubble.create_text(
            0, 0,
            text=timestamp,
            font=time_font,
            anchor="nw"
        )

        bubble.update_idletasks()
        message_box = bubble.bbox(message_text_id)
        time_box = bubble.bbox(time_id)

        message_height = message_box[3] - message_box[1]
        message_width = message_box[2] - message_box[0]
        time_width = time_box[2] - time_box[0]
        time_height = time_box[3] - time_box[1]

        bubble_width = max(
            145,
            min(
                max(name_width, message_width, time_width, quote_width) + 30,
                430
            )
        )
        bubble_height = content_top + message_height + time_height + 14

        bubble.configure(width=bubble_width, height=bubble_height)

        # Hilfstexte aus der Messphase entfernen.
        bubble.delete(name_id)
        bubble.delete(message_text_id)
        bubble.delete(time_id)
        if quote_id is not None:
            bubble.delete(quote_id)

        radius = 13
        bubble.create_rectangle(
            radius, 0,
            bubble_width - radius, bubble_height,
            fill=bubble_color,
            outline=bubble_color
        )
        bubble.create_rectangle(
            0, radius,
            bubble_width, bubble_height - radius,
            fill=bubble_color,
            outline=bubble_color
        )

        corners = [
            (0, 0),
            (bubble_width - radius * 2, 0),
            (0, bubble_height - radius * 2),
            (bubble_width - radius * 2, bubble_height - radius * 2)
        ]
        for x, y in corners:
            bubble.create_oval(
                x, y,
                x + radius * 2, y + radius * 2,
                fill=bubble_color,
                outline=bubble_color
            )

        bubble.create_text(
            10, 6,
            text=username,
            font=name_font,
            fill="#25a55f" if not own_message else self.theme["fg"],
            anchor="nw"
        )

        if quote_display:
            quote_top = 6 + name_height + 5
            quote_bottom = quote_top + quote_height + 2
            bubble.create_rectangle(
                10, quote_top,
                bubble_width - 10, quote_bottom,
                fill=self.theme["bg"],
                outline=self.theme["bg"]
            )
            bubble.create_rectangle(
                10, quote_top,
                13, quote_bottom,
                fill="#25a55f",
                outline="#25a55f"
            )
            bubble.create_text(
                18,
                quote_top,
                text=quote_display,
                font=quote_font,
                fill="#777777" if not self.dark_mode else "#b8b8b8",
                width=390,
                justify="left",
                anchor="nw"
            )

        bubble.create_text(
            10,
            content_top,
            text=message,
            font=message_font,
            fill=self.theme["fg"],
            width=400,
            justify="left",
            anchor="nw"
        )

        bubble.create_text(
            bubble_width - 10,
            bubble_height - 5,
            text=timestamp,
            font=time_font,
            fill="#888888",
            anchor="se"
        )

        avatar = self.create_avatar_widget(
            row, username, 34, background
        )
        if own_message:
            avatar.pack(side="right", padx=(0, 5))
            bubble.pack(side="right", padx=(5, 3))
        else:
            avatar.pack(side="left", padx=(5, 0))
            bubble.pack(side="left", padx=(5, 3))
        row._chatto_avatar_widget = avatar

        if server_message_id:
            self.message_widgets[server_message_id] = row
            self.message_data[server_message_id] = {
                "username": username,
                "text": message,
                "time": timestamp,
                "reply_to": reply_to
            }

            # Rechtsklick öffnet das Menü für Antworten und (eigene) Löschung.
            row.bind(
                "<Button-3>",
                lambda event, mid=server_message_id:
                self.show_message_menu(event, mid)
            )
            bubble.bind(
                "<Button-3>",
                lambda event, mid=server_message_id:
                self.show_message_menu(event, mid)
            )

        self.update_scroll()

    def show_message_menu(self, event, message_id):
        """Kontextmenü mit Antworten und – bei eigenen Nachrichten – Löschen."""
        info = self.message_data.get(message_id)
        if not info:
            return

        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(
            label="Antworten",
            command=lambda mid=message_id: self.start_reply(mid)
        )

        if info.get("username") == self.username:
            menu.add_separator()
            menu.add_command(
                label="Nachricht löschen",
                command=lambda mid=message_id: self.delete_own_message(mid)
            )

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def start_reply(self, message_id):
        info = self.message_data.get(message_id)
        if not info:
            return

        self.reply_to = {
            "message_id": message_id,
            "username": info.get("username", "Unbekannt"),
            "text": info.get("text", "")
        }

        preview = str(self.reply_to["text"]).replace("\n", " ")
        if len(preview) > 100:
            preview = preview[:97] + "..."

        if self.reply_preview_label and self.reply_preview_frame:
            self.reply_preview_label.config(
                text=f"Antwort an {self.reply_to['username']}: {preview}"
            )
            self.reply_preview_frame.pack(
                fill="x",
                pady=(0, 6)
            )

        if hasattr(self, "message_entry"):
            self.message_entry.focus_set()

    def cancel_reply(self):
        self.reply_to = None
        if self.reply_preview_frame:
            self.reply_preview_frame.pack_forget()

    def show_message_reply_error(self, message):
        messagebox.showerror(
            "Antwort nicht gesendet",
            message,
            parent=self.root
        )

    def delete_own_message(self, message_id):
        """Löschanfrage an den Server senden; der Server prüft den Besitzer."""
        if not messagebox.askyesno(
            "Nachricht löschen",
            "Möchtest du diese eigene Nachricht wirklich für alle löschen?",
            parent=self.root
        ):
            return

        if not self.send_packet({
            "type": "delete_message",
            "message_id": message_id
        }):
            messagebox.showerror(
                "Nachricht löschen",
                "Die Löschanfrage konnte nicht an den Server gesendet werden.",
                parent=self.root
            )

    def remove_message(self, message_id):
        """Eine vom Server bestätigte Löschung im Chatfenster anzeigen."""
        row = self.message_widgets.pop(message_id, None)
        self.message_data.pop(message_id, None)

        if self.reply_to and self.reply_to.get("message_id") == message_id:
            self.cancel_reply()

        if row is not None:
            try:
                if row.winfo_exists():
                    row.destroy()
            except tk.TclError:
                pass
            self.update_scroll()

    def show_message_delete_error(self, message):
        messagebox.showerror(
            "Nachricht konnte nicht gelöscht werden",
            message,
            parent=self.root
        )

    # ---------------- SYSTEM MESSAGES ----------------

    def add_system_message(self, message, timestamp=None):

        if not self.chat_frame:
            return

        if timestamp is None:
            timestamp = datetime.now().strftime("%H:%M")

        row = tk.Frame(
            self.chat_frame,
            bg=self.get_background()
        )

        row.pack(
            fill="x",
            pady=5
        )

        text = f"{message}  ·  {timestamp}"

        tk.Label(
            row,
            text=text,
            font=("Arial", 9),
            fg="#888888",
            bg=self.get_background()
        ).pack()

        self.update_scroll()

    # ---------------- NOTIFICATIONS ----------------

    def show_notification(self, username, message):

        if Notification is None:
            return

        try:

            toast = Notification(
                app_id="Chatto",
                title=f"Neue Nachricht von {username}",
                msg=message[:250],
                duration="short"
            )

            toast.show()

        except Exception as error:

            print(
                f"BENACHRICHTIGUNGSFEHLER: {error}"
            )

    # ---------------- RECEIVE MESSAGES ----------------

    def receive_messages(self, file, current_session):

        try:

            while self.connected and current_session == self.session_id:

                # Profilbild-Pakete können deutlich größer als Chatnachrichten sein.
                line = file.readline(400000)

                if not line:
                    break

                data = json.loads(
                    line.decode("utf-8")
                )

                message_type = data.get("type")

                if message_type == "chat":

                    username = data.get(
                        "username",
                        "Unbekannt"
                    )

                    message = data.get(
                        "text",
                        ""
                    )

                    timestamp = data.get(
                        "time",
                        datetime.now().strftime("%H:%M")
                    )
                    message_id = data.get("message_id")
                    reply_to = data.get("reply_to")

                    self.root.after(
                        0,
                        lambda u=username, m=message, t=timestamp, mid=message_id, rt=reply_to:
                        self.add_message(u, m, t, mid, rt)
                    )

                    if username != self.username:

                        self.root.after(
                            0,
                            lambda u=username, m=message:
                            self.show_notification(u, m)
                        )

                elif message_type == "message_deleted":
                    message_id = data.get("message_id")
                    if message_id:
                        self.root.after(
                            0,
                            lambda mid=message_id: self.remove_message(mid)
                        )

                elif message_type == "message_delete_error":
                    error_message = data.get(
                        "message",
                        "Diese Nachricht konnte nicht gelöscht werden."
                    )
                    self.root.after(
                        0,
                        lambda msg=error_message: self.show_message_delete_error(msg)
                    )

                elif message_type == "message_reply_error":
                    error_message = data.get(
                        "message",
                        "Auf diese Nachricht kann nicht mehr geantwortet werden."
                    )
                    self.root.after(
                        0,
                        lambda msg=error_message: self.show_message_reply_error(msg)
                    )

                elif message_type == "profile_update":
                    profile_username = data.get("username", "")
                    image_data = data.get("image_data", "")
                    if profile_username:
                        self.root.after(
                            0,
                            lambda u=profile_username, image=image_data:
                            self.apply_profile_update(u, image)
                        )

                elif message_type == "profile_error":
                    error_message = data.get("message", "Profilbild konnte nicht gespeichert werden.")
                    self.root.after(
                        0,
                        lambda msg=error_message: messagebox.showerror(
                            "Profilbild", msg, parent=self.root
                        )
                    )

                elif message_type == "user_list":
                    users = data.get("users", [])
                    self.root.after(
                        0,
                        lambda u=users: self.update_online_list(u)
                    )

                elif message_type == "typing":
                    username = data.get("username", "Unbekannt")
                    active = bool(data.get("active", False))
                    self.root.after(
                        0,
                        lambda u=username, a=active:
                        self.set_user_typing(u, a)
                    )

                elif message_type == "system":

                    message = data.get(
                        "text",
                        ""
                    )

                    timestamp = data.get(
                        "time",
                        datetime.now().strftime("%H:%M")
                    )

                    self.root.after(
                        0,
                        lambda m=message, t=timestamp:
                        self.add_system_message(m, t)
                    )

        except (OSError, ValueError) as error:

            print(
                f"EMPFANGSFEHLER: {error}"
            )

        finally:

            try:
                file.close()
            except OSError:
                pass

            if current_session == self.session_id:

                self.root.after(
                    0,
                    lambda: self.connection_lost(current_session)
                )

    def connection_lost(self, current_session):

        if current_session != self.session_id:
            return

        if not self.connected:
            return

        self.connected = False

        if self.client:

            try:
                self.client.close()
            except OSError:
                pass

            self.client = None

        messagebox.showerror(
            "Verbindung getrennt",
            "Die Verbindung zum Chatto-Server wurde unterbrochen."
        )

        self.username = None

        self.show_login_screen()

    # ---------------- SEND MESSAGE ----------------

    def send_message(self):

        if not self.connected or not self.client:

            messagebox.showerror(
                "Fehler",
                "Du bist nicht mit dem Server verbunden."
            )

            return

        message = self.message_entry.get().strip()

        if not message:
            return

        if len(message) > 2000:

            messagebox.showerror(
                "Fehler",
                "Nachrichten dürfen höchstens 2000 Zeichen lang sein."
            )

            return

        try:

            payload = {
                "type": "message",
                "text": message
            }

            if self.reply_to:
                payload["reply_to_message_id"] = self.reply_to["message_id"]

            self.stop_typing()

            if not self.send_packet(payload):
                raise OSError("Nachricht konnte nicht gesendet werden.")

            self.message_entry.delete(
                0,
                tk.END
            )
            self.cancel_reply()

            # Die Nachricht wird vom Server an alle Clients inklusive
            # des Absenders zurückgesendet und dort mit ihrer ID angezeigt.

        except OSError as error:

            messagebox.showerror(
                "Sende-Fehler",
                str(error)
            )

    # ---------------- SETTINGS WINDOW ----------------

    def open_settings(self):

        window = tk.Toplevel(self.root)
        window.title("Chatto – Einstellungen")
        window.geometry("430x560")
        window.resizable(False, False)
        window.configure(bg=self.theme["bg"])
        window.transient(self.root)
        window.protocol(
            "WM_DELETE_WINDOW",
            lambda: (setattr(self, "profile_preview_parent", None),
                     setattr(self, "profile_preview_widget", None), window.destroy())
        )

        tk.Label(
            window, text="Einstellungen", font=("Arial", 20, "bold"),
            bg=self.theme["bg"], fg=self.theme["fg"]
        ).pack(pady=(16, 8))

        # Profilbild-Bereich
        profile_frame = tk.LabelFrame(
            window, text="Profilbild", padx=12, pady=8,
            bg=self.theme["bg"], fg=self.theme["fg"]
        )
        profile_frame.pack(fill="x", padx=22, pady=(4, 10))

        self.profile_preview_parent = tk.Frame(
            profile_frame, bg=self.theme["bg"]
        )
        self.profile_preview_parent.pack()
        self.update_profile_preview()

        profile_buttons = tk.Frame(profile_frame, bg=self.theme["bg"])
        profile_buttons.pack(pady=(3, 0))

        upload_state = tk.NORMAL if self.connected and self.username else tk.DISABLED
        tk.Button(
            profile_buttons, text="Bild hochladen", width=16,
            state=upload_state,
            command=lambda: self.upload_profile_picture(window)
        ).pack(side="left", padx=4)
        tk.Button(
            profile_buttons, text="Bild entfernen", width=16,
            state=upload_state,
            command=lambda: self.remove_profile_picture(window)
        ).pack(side="left", padx=4)

        if not self.connected or not self.username:
            tk.Label(
                profile_frame,
                text="Melde dich an, um ein Profilbild festzulegen.",
                font=("Arial", 8), bg=self.theme["bg"], fg="#888888"
            ).pack(pady=(5, 0))

        dark_var = tk.BooleanVar(value=self.settings["dark_mode"])
        tk.Checkbutton(
            window, text="Dark Mode aktivieren", variable=dark_var,
            bg=self.theme["bg"], fg=self.theme["fg"],
            selectcolor=self.theme["entry"],
            activebackground=self.theme["bg"],
            activeforeground=self.theme["fg"]
        ).pack(anchor="w", padx=35, pady=(8, 10))

        tk.Label(
            window, text="Chat-Hintergrund", font=("Arial", 12, "bold"),
            bg=self.theme["bg"], fg=self.theme["fg"]
        ).pack(anchor="w", padx=35, pady=(5, 5))

        background_var = tk.StringVar(value=self.settings["chat_background"])
        tk.OptionMenu(
            window, background_var, *BACKGROUNDS.keys()
        ).pack(anchor="w", padx=35)

        def save():
            self.settings["dark_mode"] = dark_var.get()
            self.settings["chat_background"] = background_var.get()
            self.save_settings()
            self.apply_theme()

            self.profile_preview_parent = None
            self.profile_preview_widget = None
            window.destroy()

            if self.username:
                self.show_chat_screen()
            else:
                self.show_login_screen()

        tk.Button(
            window, text="Speichern", width=20, command=save
        ).pack(pady=18)

    # ---------------- LOGOUT ----------------

    def logout(self):

        if not messagebox.askyesno(
            "Abmelden",
            "Möchtest du dich wirklich abmelden?"
        ):
            return

        self.session_id += 1

        self.stop_typing()
        self.typing_users.clear()
        self.online_users.clear()

        if self.typing_animation_job:
            try:
                self.root.after_cancel(self.typing_animation_job)
            except tk.TclError:
                pass
            self.typing_animation_job = None

        self.connected = False

        if self.client:

            try:
                self.client.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

            try:
                self.client.close()
            except OSError:
                pass

            self.client = None

        self.username = None

        self.show_login_screen()

    # ---------------- CLOSE APP ----------------

    def close_app(self):

        self.session_id += 1

        self.stop_typing()

        self.connected = False

        if self.client:

            try:
                self.client.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

            try:
                self.client.close()
            except OSError:
                pass

        self.root.destroy()


# ---------------- START CHATTO ----------------

if __name__ == "__main__":

    root = tk.Tk()

    app = ChattoApp(root)

    root.mainloop()

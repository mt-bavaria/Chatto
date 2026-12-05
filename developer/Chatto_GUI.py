import json
import tkinter.font as tkfont
import socket
import threading
import tkinter as tk
from tkinter import messagebox
from datetime import datetime
import os

try:
    from winotify import Notification
except ImportError:
    Notification = None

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

        self.root.title("Chatto")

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

    # ---------------- SCREEN ----------------

    def clear_screen(self):

        for widget in self.root.winfo_children():
            widget.destroy()

        self.chat_canvas = None
        self.chat_frame = None
        self.canvas_window = None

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

        tk.Label(
            box,
            text=f"Chatto Online – {SERVER_HOST}",
            fg="gray",
            bg=self.theme["bg"]
        ).pack(pady=15)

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

    def add_message(self, username, message, timestamp=None):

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

        row.pack(
            fill="x",
            padx=12,
            pady=4
        )

        # Schriftarten
        name_font = tkfont.Font(
            family="Arial",
            size=9,
            weight="bold"
        )

        message_font = tkfont.Font(
            family="Arial",
            size=11
        )

        time_font = tkfont.Font(
            family="Arial",
            size=8
        )

        # Hilfs-Canvas zur Textmessung
        bubble = tk.Canvas(
            row,
            width=450,
            height=150,
            bg=background,
            highlightthickness=0,
            bd=0
        )

        # Texte zunächst zur Größenberechnung erstellen
        name_id = bubble.create_text(
            10, 6,
            text=username,
            font=name_font,
            anchor="nw"
        )

        message_id = bubble.create_text(
            10, 25,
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

        name_box = bubble.bbox(name_id)
        message_box = bubble.bbox(message_id)
        time_box = bubble.bbox(time_id)

        name_height = name_box[3] - name_box[1]
        message_height = message_box[3] - message_box[1]

        name_width = name_box[2] - name_box[0]
        message_width = message_box[2] - message_box[0]
        time_width = time_box[2] - time_box[0]
        time_height = time_box[3] - time_box[1]

        # Blasengröße
        bubble_width = max(
            145,
            min(
                max(name_width, message_width, time_width) + 20,
                430
            )
        )

        bubble_height = (
            6
            + name_height
            + 5
            + message_height
            + time_height
            + 14
        )

        bubble.configure(
            width=bubble_width,
            height=bubble_height
        )

        # Hilfstexte entfernen
        bubble.delete(name_id)
        bubble.delete(message_id)
        bubble.delete(time_id)

        # Abgerundete Hintergrundfläche – ursprüngliche Form
        radius = 13

        # Mittlere Flächen
        bubble.create_rectangle(
            radius,
            0,
            bubble_width - radius,
            bubble_height,
            fill=bubble_color,
            outline=bubble_color
        )

        bubble.create_rectangle(
            0,
            radius,
            bubble_width,
            bubble_height - radius,
            fill=bubble_color,
            outline=bubble_color
        )

        # Vier runde Ecken
        corners = [
            (0, 0),
            (bubble_width - radius * 2, 0),
            (0, bubble_height - radius * 2),
            (
                bubble_width - radius * 2,
                bubble_height - radius * 2
            )
        ]

        for x, y in corners:

            bubble.create_oval(
                x,
                y,
                x + radius * 2,
                y + radius * 2,
                fill=bubble_color,
                outline=bubble_color
            )

        # Benutzername
        bubble.create_text(
            10,
            6,
            text=username,
            font=name_font,
            fill="#25a55f" if not own_message else self.theme["fg"],
            anchor="nw"
        )

        # Nachricht
        message_y = 6 + name_height + 5

        bubble.create_text(
            10,
            message_y,
            text=message,
            font=message_font,
            fill=self.theme["fg"],
            width=400,
            justify="left",
            anchor="nw"
        )

        # Uhrzeit rechts unten
        bubble.create_text(
            bubble_width - 10,
            bubble_height - 5,
            text=timestamp,
            font=time_font,
            fill="#888888",
            anchor="se"
        )

        bubble.pack(
            side="right" if own_message else "left",
            padx=5
        )

        self.update_scroll()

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

                line = file.readline(10000)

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

                    self.root.after(
                        0,
                        lambda u=username, m=message, t=timestamp:
                        self.add_message(u, m, t)
                    )

                    if username != self.username:

                        self.root.after(
                            0,
                            lambda u=username, m=message:
                            self.show_notification(u, m)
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

            self.stop_typing()

            if not self.send_packet(payload):
                raise OSError("Nachricht konnte nicht gesendet werden.")

            self.message_entry.delete(
                0,
                tk.END
            )

            self.add_message(
                self.username,
                message
            )

        except OSError as error:

            messagebox.showerror(
                "Sende-Fehler",
                str(error)
            )

    # ---------------- SETTINGS WINDOW ----------------

    def open_settings(self):

        window = tk.Toplevel(self.root)

        window.title("Chatto – Einstellungen")
        window.geometry("400x350")
        window.resizable(False, False)

        window.configure(
            bg=self.theme["bg"]
        )

        tk.Label(
            window,
            text="Einstellungen",
            font=("Arial", 20, "bold"),
            bg=self.theme["bg"],
            fg=self.theme["fg"]
        ).pack(pady=20)

        dark_var = tk.BooleanVar(
            value=self.settings["dark_mode"]
        )

        tk.Checkbutton(
            window,
            text="Dark Mode aktivieren",
            variable=dark_var,
            bg=self.theme["bg"],
            fg=self.theme["fg"],
            selectcolor=self.theme["entry"],
            activebackground=self.theme["bg"],
            activeforeground=self.theme["fg"]
        ).pack(
            anchor="w",
            padx=35,
            pady=10
        )

        tk.Label(
            window,
            text="Chat-Hintergrund",
            font=("Arial", 12, "bold"),
            bg=self.theme["bg"],
            fg=self.theme["fg"]
        ).pack(
            anchor="w",
            padx=35,
            pady=(15, 5)
        )

        background_var = tk.StringVar(
            value=self.settings["chat_background"]
        )

        tk.OptionMenu(
            window,
            background_var,
            *BACKGROUNDS.keys()
        ).pack(
            anchor="w",
            padx=35
        )

        def save():

            self.settings["dark_mode"] = dark_var.get()

            self.settings["chat_background"] = background_var.get()

            self.save_settings()

            self.apply_theme()

            window.destroy()

            if self.username:
                self.show_chat_screen()
            else:
                self.show_login_screen()

        tk.Button(
            window,
            text="Speichern",
            width=20,
            command=save
        ).pack(pady=30)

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

import json
import socket
import threading
import tkinter as tk
from tkinter import messagebox

try:
    from winotify import Notification
except ImportError:
    Notification = None

import auth

SERVER_HOST = auth.SERVER_HOST
SERVER_PORT = auth.SERVER_PORT


class ChattoApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Chatto")
        self.root.geometry("700x500")
        self.root.minsize(500, 400)
        self.username = None
        self.client = None
        self.connected = False
        self.chat_text = None
        self.show_login_screen()
        self.root.protocol("WM_DELETE_WINDOW", self.close_app)

    def clear_screen(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def show_login_screen(self):
        self.clear_screen()
        box = tk.Frame(self.root, padx=30, pady=20)
        box.pack(expand=True)
        tk.Label(box, text="Chatto", font=("Arial", 26, "bold")).pack(pady=(0, 20))
        tk.Label(box, text="Benutzername").pack(anchor="w")
        self.username_entry = tk.Entry(box, width=32)
        self.username_entry.pack(pady=(4, 12))
        tk.Label(box, text="Passwort").pack(anchor="w")
        self.password_entry = tk.Entry(box, width=32, show="*")
        self.password_entry.pack(pady=(4, 15))
        tk.Button(box, text="Anmelden", width=25, command=self.login).pack(pady=4)
        tk.Button(box, text="Konto erstellen", width=25, command=self.register).pack(pady=4)
        tk.Button(box, text="Konto löschen", width=25, command=self.delete_account).pack(pady=4)
        tk.Label(box, text=f"Chatto Online – {SERVER_HOST}", fg="gray").pack(pady=(18, 0))
        self.username_entry.focus_set()

    def register(self):
        username, password = self.username_entry.get().strip(), self.password_entry.get()
        if not username or not password:
            messagebox.showerror("Fehler", "Bitte Benutzername und Passwort eingeben.")
            return
        ok, message = auth.register_user(username, password)
        (messagebox.showinfo if ok else messagebox.showerror)("Konto erstellen", message)
        if ok:
            self.password_entry.delete(0, tk.END)

    def delete_account(self):
        username, password = self.username_entry.get().strip(), self.password_entry.get()
        if not username or not password:
            messagebox.showerror("Fehler", "Bitte Benutzername und Passwort eingeben.")
            return
        if not messagebox.askyesno("Konto löschen", f"Möchtest du '{username}' wirklich dauerhaft löschen?"):
            return
        ok, message = auth.delete_user(username, password)
        (messagebox.showinfo if ok else messagebox.showerror)("Konto löschen", message)
        if ok:
            self.username_entry.delete(0, tk.END)
            self.password_entry.delete(0, tk.END)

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
                (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
            )

            file = self.client.makefile("rb")
            line = file.readline(10000)

            if not line:
                raise ConnectionError("Keine Antwort vom Server.")

            response = json.loads(line.decode("utf-8"))

            if not response.get("ok"):
                self.client.close()
                self.client = None

                messagebox.showerror(
                    "Anmeldung fehlgeschlagen",
                    response.get("message", "Anmeldung fehlgeschlagen.")
                )
                return

            self.username = response.get("username", username)
            self.connected = True

            self.show_chat_screen()

            threading.Thread(
                target=self.receive_messages,
                args=(file,),
                daemon=True
            ).start()

        except (OSError, ValueError) as error:
            if self.client:
                self.client.close()
                self.client = None

            messagebox.showerror(
                "Verbindungsfehler",
                f"Chatto-Server nicht erreichbar:\n{error}"
            )

    def show_chat_screen(self):
        self.root.geometry("800x600")
        self.root.minsize(600, 450)
        self.clear_screen()
        top = tk.Frame(self.root, padx=10, pady=10)
        top.pack(fill="x")
        tk.Label(top, text=f"Chatto – Angemeldet als {self.username}", font=("Arial", 14, "bold")).pack(side="left")
        self.chat_text = tk.Text(self.root, state="disabled", wrap="word", font=("Arial", 11))
        self.chat_text.pack(fill="both", expand=True, padx=10, pady=5)
        bottom = tk.Frame(self.root, padx=10, pady=10)
        bottom.pack(fill="x")
        self.message_entry = tk.Entry(bottom, font=("Arial", 11))
        self.message_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.message_entry.bind("<Return>", lambda event: self.send_message())
        tk.Button(bottom, text="Senden", command=self.send_message).pack(side="right")
        self.message_entry.focus_set()

    def add_chat_message(self, message):
        if self.chat_text:
            self.chat_text.config(state="normal")
            self.chat_text.insert(tk.END, message + "\n")
            self.chat_text.see(tk.END)
            self.chat_text.config(state="disabled")

    def receive_messages(self, file):
        try:
            for line in file:
                packet = json.loads(line.decode("utf-8"))
                if packet.get("type") == "chat":
                    message = packet.get("text", "")
                    self.root.after(0, self.add_chat_message, message)
                    self.root.after(0, self.show_notification, message)
        except (OSError, ValueError, UnicodeDecodeError):
            pass
        finally:
            self.connected = False
            try:
                self.root.after(0, self.add_chat_message, "[Chatto] Verbindung zum Server beendet.")
            except tk.TclError:
                pass

    def show_notification(self, message):
        """Zeigt eine Windows-Benachrichtigung für eine eingehende Chat-Nachricht."""

        if Notification is None:
            print("FEHLER: winotify ist nicht installiert!")
            return

        try:
            toast = Notification(
                app_id="Chatto.Application",
                title="Neue Chatto-Nachricht",
                msg=message[:250],
                duration="short"
            )

            toast.show()
            print("Chatto-Benachrichtigung wurde ausgelöst.")

        except Exception as error:
            print(f"BENACHRICHTIGUNGSFEHLER: {error}")

    def send_message(self):
        if not self.connected or not self.client:
            messagebox.showerror("Fehler", "Du bist nicht mit dem Server verbunden.")
            return
        message = self.message_entry.get().strip()
        if not message:
            return
        if len(message) > 2000:
            messagebox.showerror("Fehler", "Nachrichten dürfen höchstens 2000 Zeichen lang sein.")
            return
        try:
            payload = {"type": "message", "text": message}
            self.client.sendall((json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))
            self.message_entry.delete(0, tk.END)
            self.add_chat_message(f"Du: {message}")
        except OSError as error:
            messagebox.showerror("Sende-Fehler", str(error))

    def close_app(self):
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


if __name__ == "__main__":
    root = tk.Tk()
    ChattoApp(root)
    root.mainloop()

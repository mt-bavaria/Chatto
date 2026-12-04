import socket
import threading
import tkinter as tk
from tkinter import messagebox

import auth


HOST = "127.0.0.1"
PORT = 5050


class ChattoApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Chatto")
        self.root.geometry("700x500")
        self.root.minsize(500, 400)

        self.username = None
        self.client = None
        self.connected = False

        self.username_entry = None
        self.password_entry = None
        self.message_entry = None
        self.chat_text = None

        self.show_login_screen()

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self.close_app
        )

    def clear_screen(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def show_login_screen(self):
        self.clear_screen()

        container = tk.Frame(self.root, padx=30, pady=20)
        container.pack(expand=True)

        title = tk.Label(
            container,
            text="Chatto",
            font=("Arial", 26, "bold")
        )
        title.pack(pady=(0, 20))

        tk.Label(
            container,
            text="Benutzername"
        ).pack(anchor="w")

        self.username_entry = tk.Entry(
            container,
            width=32
        )
        self.username_entry.pack(pady=(4, 12))

        tk.Label(
            container,
            text="Passwort"
        ).pack(anchor="w")

        self.password_entry = tk.Entry(
            container,
            width=32,
            show="*"
        )
        self.password_entry.pack(pady=(4, 15))

        tk.Button(
            container,
            text="Anmelden",
            width=25,
            command=self.login
        ).pack(pady=4)

        tk.Button(
            container,
            text="Konto erstellen",
            width=25,
            command=self.register
        ).pack(pady=4)

        tk.Button(
            container,
            text="Konto löschen",
            width=25,
            command=self.delete_account
        ).pack(pady=4)

        tk.Label(
            container,
            text="Chatto – dein eigener Chat",
            fg="gray"
        ).pack(pady=(18, 0))

        self.username_entry.focus_set()

    def register(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        if not username or not password:
            messagebox.showerror(
                "Fehler",
                "Bitte gib einen Benutzernamen "
                "und ein Passwort ein."
            )
            return

        success, message = auth.register_user(
            username,
            password
        )

        if success:
            messagebox.showinfo(
                "Konto erstellt",
                message
            )

            self.password_entry.delete(0, tk.END)

        else:
            messagebox.showerror(
                "Registrierung fehlgeschlagen",
                message
            )

    def login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        if not username or not password:
            messagebox.showerror(
                "Fehler",
                "Bitte gib deinen Benutzernamen "
                "und dein Passwort ein."
            )
            return

        success, result = auth.login_user(
            username,
            password
        )

        if not success:
            messagebox.showerror(
                "Anmeldung fehlgeschlagen",
                result
            )
            return

        self.username = result

        if not self.connect_to_server():
            self.username = None
            return

        self.show_chat_screen()

    def delete_account(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        if not username or not password:
            messagebox.showerror(
                "Fehler",
                "Gib deinen Benutzernamen "
                "und dein Passwort ein."
            )
            return

        confirmed = messagebox.askyesno(
            "Konto löschen",
            f"Möchtest du das Konto '{username}' "
            "wirklich dauerhaft löschen?\n\n"
            "Diese Aktion kann nicht rückgängig "
            "gemacht werden."
        )

        if not confirmed:
            return

        success, message = auth.delete_user(
            username,
            password
        )

        if success:
            messagebox.showinfo(
                "Konto gelöscht",
                message
            )

            self.username_entry.delete(0, tk.END)
            self.password_entry.delete(0, tk.END)

        else:
            messagebox.showerror(
                "Löschen fehlgeschlagen",
                message
            )

    def connect_to_server(self):
        self.client = socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM
        )

        try:
            self.client.connect((HOST, PORT))

            greeting = ""

            while "\n" not in greeting:
                data = self.client.recv(1024)

                if not data:
                    raise ConnectionError(
                        "Der Server hat die Verbindung beendet."
                    )

                greeting += data.decode("utf-8")

            first_line, remaining = greeting.split(
                "\n",
                1
            )

            if first_line.strip() != "NAME":
                raise ConnectionError(
                    "Der Server hat unerwartet geantwortet."
                )

            self.client.sendall(
                f"{self.username}\n".encode("utf-8")
            )

            self.connected = True
            return True

        except (OSError, ConnectionError) as error:
            messagebox.showerror(
                "Verbindungsfehler",
                "Die Verbindung zum Chatto-Server "
                "konnte nicht hergestellt werden.\n\n"
                f"{error}\n\n"
                "Bitte starte zuerst den Server."
            )

            if self.client:
                try:
                    self.client.close()
                except OSError:
                    pass

            self.client = None
            self.connected = False
            return False

    def show_chat_screen(self):
        self.root.geometry("800x600")
        self.root.minsize(800, 600)
        self.root.resizable(True, True)

        self.clear_screen()

        top_frame = tk.Frame(self.root, padx=10, pady=10)
        top_frame.pack(fill="x")

        tk.Label(
            top_frame,
            text=f"Chatto – Angemeldet als {self.username}",
            font=("Arial", 14, "bold")
        ).pack(side="left")

        self.chat_text = tk.Text(
            self.root,
            state="disabled",
            wrap="word",
            font=("Arial", 11)
        )
        self.chat_text.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=5
        )

        bottom_frame = tk.Frame(
            self.root,
            padx=10,
            pady=10
        )
        bottom_frame.pack(fill="x")

        self.message_entry = tk.Entry(
            bottom_frame,
            font=("Arial", 11)
        )
        self.message_entry.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(0, 8)
        )

        self.message_entry.bind(
            "<Return>",
            lambda event: self.send_message()
        )

        tk.Button(
            bottom_frame,
            text="Senden",
            command=self.send_message
        ).pack(side="right")

        self.message_entry.focus_set()

        receiver = threading.Thread(
            target=self.receive_messages,
            daemon=True
        )
        receiver.start()

    def add_chat_message(self, message):
        if not self.chat_text:
            return

        self.chat_text.config(state="normal")
        self.chat_text.insert(tk.END, message + "\n")
        self.chat_text.see(tk.END)
        self.chat_text.config(state="disabled")

    def receive_messages(self):
        buffer = ""

        try:
            while self.connected and self.client:
                data = self.client.recv(4096)

                if not data:
                    break

                buffer += data.decode("utf-8")

                while "\n" in buffer:
                    message, buffer = buffer.split(
                        "\n",
                        1
                    )

                    if message:
                        self.root.after(
                            0,
                            self.add_chat_message,
                            message
                        )

        except OSError:
            pass

        finally:
            self.connected = False

            try:
                self.root.after(
                    0,
                    self.add_chat_message,
                    "[Chatto] Verbindung zum Server beendet."
                )
            except tk.TclError:
                pass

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

        if "\n" in message or "\r" in message:
            messagebox.showerror(
                "Fehler",
                "Die Nachricht enthält ungültige Zeilenumbrüche."
            )
            return

        try:
            self.client.sendall(
                f"{message}\n".encode("utf-8")
            )

            self.message_entry.delete(0, tk.END)

            self.add_chat_message(
                f"Du: {message}"
            )

        except OSError as error:
            messagebox.showerror(
                "Sende-Fehler",
                f"Die Nachricht konnte nicht gesendet werden.\n{error}"
            )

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
    app = ChattoApp(root)
    root.mainloop()
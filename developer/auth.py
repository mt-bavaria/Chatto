
import json
import socket

SERVER_HOST = "100.72.90.126"
SERVER_PORT = 5050
TIMEOUT = 10


def request(action, username, password):
    with socket.create_connection(
        (SERVER_HOST, SERVER_PORT),
        timeout=TIMEOUT
    ) as conn:

        payload = {
            "action": action,
            "username": username,
            "password": password
        }

        conn.sendall(
            (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        )

        file = conn.makefile("rb")
        line = file.readline(10000)

        if not line:
            return False, "Der Server hat keine Antwort gesendet."

        result = json.loads(line.decode("utf-8"))

        return (
            bool(result.get("ok")),
            result.get("message", "Unbekannte Serverantwort.")
        )


def register_user(username, password):
    try:
        return request("register", username.strip(), password)
    except (OSError, ValueError) as error:
        return False, f"Server nicht erreichbar: {error}"


def delete_user(username, password):
    try:
        return request("delete", username.strip(), password)
    except (OSError, ValueError) as error:
        return False, f"Server nicht erreichbar: {error}"

def login_user(username, password):
    try:
        ok, message = request("login", username.strip(), password)

        if ok:
            return True, username.strip()

        return False, message

    except (OSError, ValueError) as error:
        return False, f"Server nicht erreichbar: {error}"

# server.py
import socket
import threading

HOST = "0.0.0.0"
PORT = 5000

# מצב משותף
clients = {}       # username -> (conn, addr)
peer_of = {}       # username -> partner or None
lock = threading.Lock()

def send_line(conn, line: str):
    try:
        conn.sendall((line + "\n").encode())
    except Exception:
        pass

def list_users():
    with lock:
        return ",".join(sorted(clients.keys()))

def broadcast_pair(a, b):
    with lock:
        if a in clients:
            send_line(clients[a][0], f"PAIRED {a} {b}")
        if b in clients:
            send_line(clients[b][0], f"PAIRED {a} {b}")

def unpair(user, notify=True):
    with lock:
        partner = peer_of.get(user)
        peer_of[user] = None
        if partner and peer_of.get(partner) == user:
            peer_of[partner] = None
            if notify and partner in clients:
                send_line(clients[partner][0], "UNPAIRED")

def handle_client(conn, addr):
    username = None
    try:
        # קבלת HELLO <username>
        buffer = ""
        while "\n" not in buffer:
            data = conn.recv(4096)
            if not data:
                conn.close(); return
            buffer += data.decode(errors="replace")
        first, buffer = buffer.split("\n", 1)
        first = first.strip()
        if not first.startswith("HELLO "):
            send_line(conn, "ERROR Expected 'HELLO <username>'")
            conn.close(); return
        requested = first.split(" ", 1)[1].strip()

        with lock:
            if requested in clients:
                send_line(conn, "ERROR Username already in use")
                conn.close(); return
            clients[requested] = (conn, addr)
            peer_of[requested] = None
        username = requested
        send_line(conn, "OK")

        # לולאת פקודות
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            buffer += chunk.decode(errors="replace")
            while "\n" in buffer:
                raw, buffer = buffer.split("\n", 1)
                cmd = raw.strip()
                if not cmd:
                    continue

                if cmd == "QUIT":
                    send_line(conn, "BYE")
                    raise ConnectionAbortedError()

                if cmd == "LIST":
                    send_line(conn, "USERS " + list_users())
                    continue

                if cmd.startswith("CHAT "):
                    target = cmd.split(" ", 1)[1].strip()
                    with lock:
                        if target not in clients:
                            send_line(conn, f"ERROR user '{target}' not found")
                            continue
                        if peer_of.get(username):
                            send_line(conn, "ERROR already paired; LEAVE first")
                            continue
                        if peer_of.get(target):
                            send_line(conn, f"ERROR user '{target}' already paired")
                            continue
                        peer_of[username] = target
                        peer_of[target] = username
                    broadcast_pair(username, target)
                    continue

                if cmd == "LEAVE":
                    unpair(username, notify=True)
                    send_line(conn, "UNPAIRED")
                    continue

                if cmd.startswith("MSG "):
                    text = cmd[4:]
                    with lock:
                        partner = peer_of.get(username)
                        if not partner or partner not in clients:
                            send_line(conn, "ERROR not paired")
                            continue
                        dest_conn = clients[partner][0]
                    send_line(dest_conn, f"FROM {username} {text}")
                    continue

                send_line(conn, "ERROR unknown command")

    except Exception:
        pass
    finally:
        if username:
            unpair(username, notify=True)
            with lock:
                clients.pop(username, None)
                peer_of.pop(username, None)
        try:
            conn.close()
        except:
            pass

def main():
    print(f"[SERVER] Listening on {HOST}:{PORT} (TCP)")
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen(32)  # בקלות 5+ לקוחות
    try:
        while True:
            conn, addr = srv.accept()
            threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()
    finally:
        srv.close()

if __name__ == "__main__":
    main()

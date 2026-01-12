# client.py
import socket, threading, sys

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5000

def recv_loop(sock):
    try:
        buf = ""
        while True:
            data = sock.recv(4096)
            if not data:
                print("\n[!] Disconnected by server")
                break
            buf += data.decode(errors="replace")
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                print(f"<< {line}")
    except Exception:
        pass
    finally:
        try: sock.close()
        except: pass

def main():
    if len(sys.argv) < 2:
        print("usage: python client.py <username> [host] [port]")
        return
    username = sys.argv[1]
    host = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_HOST
    port = int(sys.argv[3]) if len(sys.argv) > 3 else DEFAULT_PORT

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((host, port))
    s.sendall(f"HELLO {username}\n".encode())

    first = s.recv(4096).decode(errors="replace").strip()
    if not first.startswith("OK"):
        print("server:", first)
        s.close(); return

    print("[*] Connected.")
    print("Commands: list | chat <name> | msg <text> | leave | quit")

    t = threading.Thread(target=recv_loop, args=(s,), daemon=True)
    t.start()

    try:
        while True:
            cmd = input(">> ").strip()
            if not cmd:
                continue
            if cmd == "quit":
                s.sendall(b"QUIT\n")
                break
            elif cmd == "list":
                s.sendall(b"LIST\n")
            elif cmd.startswith("chat "):
                target = cmd.split(" ", 1)[1]
                s.sendall(f"CHAT {target}\n".encode())
            elif cmd.startswith("msg "):
                text = cmd.split(" ", 1)[1]
                s.sendall(f"MSG {text}\n".encode())
            elif cmd == "leave":
                s.sendall(b"LEAVE\n")
            else:
                print("unknown command")
    finally:
        try: s.close()
        except: pass

if __name__ == "__main__":
    main()

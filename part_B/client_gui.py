# client_gui.py
import socket
import threading
import queue
import csv
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

class ChatClientGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Chat Client GUI (TCP)")
        self.root.geometry("840x560")

        self.sock = None
        self.running = False
        self.receiver_thread = None
        self.msg_queue = queue.Queue()
        self.log = []  # [{"ts":..., "dir":"RX/TX/SYS", "msg":...}]

        top = ttk.Frame(root, padding=8); top.pack(fill="x")
        ttk.Label(top, text="Host:").pack(side="left")
        self.host_var = tk.StringVar(value="127.0.0.1")
        ttk.Entry(top, textvariable=self.host_var, width=18).pack(side="left", padx=(4,10))
        ttk.Label(top, text="Port:").pack(side="left")
        self.port_var = tk.StringVar(value="5000")
        ttk.Entry(top, textvariable=self.port_var, width=7).pack(side="left", padx=(4,10))
        ttk.Label(top, text="Username:").pack(side="left")
        self.user_var = tk.StringVar(value="alice")
        ttk.Entry(top, textvariable=self.user_var, width=14).pack(side="left", padx=(4,10))
        self.connect_btn = ttk.Button(top, text="Connect", command=self.on_connect); self.connect_btn.pack(side="left")
        self.disc_btn = ttk.Button(top, text="Disconnect", command=self.on_disconnect, state="disabled"); self.disc_btn.pack(side="left", padx=(6,0))
        self.status_var = tk.StringVar(value="Disconnected"); ttk.Label(top, textvariable=self.status_var, foreground="#666").pack(side="right")

        mid = ttk.Frame(root, padding=(8,0,8,8)); mid.pack(fill="both", expand=True)
        self.text = tk.Text(mid, height=20, state="disabled", wrap="word"); self.text.pack(fill="both", expand=True)
        self.text.tag_configure("RX", foreground="blue")
        self.text.tag_configure("TX", foreground="green")
        self.text.tag_configure("SYS", foreground="gray")

        ctrl = ttk.Frame(root, padding=(8,0,8,0)); ctrl.pack(fill="x")
        ttk.Button(ctrl, text="LIST", command=self.send_list).pack(side="left")
        ttk.Label(ctrl, text="Target:").pack(side="left", padx=(10,4))
        self.target_var = tk.StringVar(value="bob")
        ttk.Entry(ctrl, textvariable=self.target_var, width=16).pack(side="left")
        ttk.Button(ctrl, text="CHAT", command=self.send_chat).pack(side="left", padx=(6,0))
        ttk.Button(ctrl, text="LEAVE", command=self.send_leave).pack(side="left", padx=(6,0))

        bottom = ttk.Frame(root, padding=8); bottom.pack(fill="x")
        self.entry_var = tk.StringVar()
        entry = ttk.Entry(bottom, textvariable=self.entry_var); entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda e: self.on_send())
        ttk.Button(bottom, text="Send", command=self.on_send).pack(side="left", padx=(8,0))
        ttk.Button(bottom, text="Export CSV", command=self.on_export_csv).pack(side="left", padx=(8,0))

        self.root.after(80, self.process_queue)

    def ui_append(self, direction, message):
        self.text.configure(state="normal")
        line = f"[{datetime.now().strftime('%H:%M:%S')}] {direction}: {message}\n"
        tag = "SYS" if direction == "SYS" else direction
        self.text.insert("end", line, tag)
        self.text.see("end")
        self.text.configure(state="disabled")

    def log_append(self, direction, message):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        self.log.append({"ts": ts, "dir": direction, "msg": message})

    def on_connect(self):
        if self.sock: return
        host = self.host_var.get().strip()
        try:
            port = int(self.port_var.get().strip())
        except ValueError:
            messagebox.showerror("Error", "Port must be an integer"); return
        username = self.user_var.get().strip()
        if not username:
            messagebox.showerror("Error", "Username is required"); return
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.connect((host, port))
            s.sendall(f"HELLO {username}\n".encode())
            resp = s.recv(4096).decode(errors="replace").strip()
            if not resp.startswith("OK"):
                messagebox.showerror("Server", resp); s.close(); return

            self.sock = s; self.running = True
            self.receiver_thread = threading.Thread(target=self.receiver_loop, daemon=True); self.receiver_thread.start()
            self.connect_btn.config(state="disabled"); self.disc_btn.config(state="normal")
            self.status_var.set(f"Connected as '{username}'")
            self.ui_append("SYS", f"Connected to {host}:{port} as {username}")
        except Exception as e:
            messagebox.showerror("Connection error", str(e))

    def on_disconnect(self):
        self.running = False
        if self.sock:
            try: self.sock.sendall(b"QUIT\n")
            except: pass
            try: self.sock.close()
            except: pass
            self.sock = None
        self.connect_btn.config(state="normal"); self.disc_btn.config(state="disabled")
        self.status_var.set("Disconnected"); self.ui_append("SYS", "Disconnected")

    def receiver_loop(self):
        try:
            buf = ""
            while self.running and self.sock:
                data = self.sock.recv(4096)
                if not data:
                    self.msg_queue.put(("SYS", "Disconnected by server")); break
                buf += data.decode(errors="replace")
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    self.msg_queue.put(("RX", line))
        except Exception as e:
            if self.running: self.msg_queue.put(("SYS", f"Receiver error: {e}"))
        finally:
            self.running = False

    def process_queue(self):
        try:
            while True:
                direction, message = self.msg_queue.get_nowait()
                if direction == "RX":
                    self.ui_append("RX", message); self.log_append("RX", message)
                else:
                    self.ui_append("SYS", message); self.log_append("SYS", message)
        except queue.Empty:
            pass
        self.root.after(80, self.process_queue)

    def safe_send(self, text: str, as_tx=True):
        if not self.sock:
            messagebox.showinfo("Info", "Not connected"); return
        try:
            self.sock.sendall((text + "\n").encode())
            if as_tx:
                self.ui_append("TX", text); self.log_append("TX", text)
        except Exception as e:
            messagebox.showerror("Send error", str(e))

    def send_list(self): self.safe_send("LIST")
    def send_chat(self):
        target = self.target_var.get().strip()
        if not target:
            messagebox.showinfo("Info", "Enter target username first"); return
        self.safe_send(f"CHAT {target}")
    def send_leave(self): self.safe_send("LEAVE")
    def on_send(self):
        msg = self.entry_var.get()
        if not msg: return
        self.safe_send(f"MSG {msg}"); self.entry_var.set("")
    def on_export_csv(self):
        if not self.log:
            messagebox.showinfo("Export CSV", "No messages to export."); return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not path: return
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["ts", "dir", "msg"])
                w.writeheader(); [w.writerow(row) for row in self.log]
            messagebox.showinfo("Export CSV", f"Saved to {path}")
        except Exception as e:
            messagebox.showerror("Export CSV", str(e))

if __name__ == "__main__":
    root = tk.Tk()
    ChatClientGUI(root)
    root.mainloop()

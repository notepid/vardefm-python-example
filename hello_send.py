"""Connect to another VardeFM station and send it one line of text.

Start `vardefm sim-pair` (or `vardefm modem` with a radio) and hello_receive.py first.
"""
import socket

MYCALL = "LB1DK"     # your own call sign
TARGET = "LB1DK-7"   # the station to call
PORT = 8300

cmd = socket.create_connection(("127.0.0.1", PORT))        # commands, text lines
data = socket.create_connection(("127.0.0.1", PORT + 1))   # your bytes
lines = cmd.makefile(newline="\r")                         # each line ends in CR


def wait(text):
    """Read lines from the modem until one starts with `text`."""
    for line in lines:
        line = line.strip()
        if line.startswith(text):
            return line
        if line == "DISCONNECTED":
            raise SystemExit("The link closed while waiting for " + text)


cmd.sendall(f"MYCALL {MYCALL}\r".encode())
cmd.sendall(f"CONNECT {MYCALL} {TARGET}\r".encode())
print(wait("CONNECTED"))

data.sendall(b"Hello from Python, over FM!\n")
wait("BUFFER 0")     # the other station has acknowledged every byte

cmd.sendall(b"DISCONNECT\r")
wait("DISCONNECTED")
print("Sent.")

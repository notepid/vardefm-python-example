"""Wait for a VardeFM connection and print what the other station sends.

Start `vardefm sim-pair` (or `vardefm modem` with a radio) first.
"""
import socket

MYCALL = "LB1DK-7"   # your own call sign
PORT = 8310          # station B of sim-pair; a real modem uses 8300

cmd = socket.create_connection(("127.0.0.1", PORT))        # commands, text lines
data = socket.create_connection(("127.0.0.1", PORT + 1))   # your bytes
lines = cmd.makefile(newline="\r")                         # each line ends in CR

cmd.sendall(f"MYCALL {MYCALL}\r".encode())
cmd.sendall(b"LISTEN ON\r")
print("Listening as", MYCALL)

for line in lines:
    line = line.strip()
    if line.startswith("CONNECTED"):
        print(line)
    if line == "DISCONNECTED":
        break

# The data arrives on the other socket: read until it has been quiet for half a second.
message = b""
data.settimeout(0.5)
try:
    while chunk := data.recv(4096):
        message += chunk
except TimeoutError:
    pass
print(message.decode())

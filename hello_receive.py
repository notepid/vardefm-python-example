"""Wait for another VardeFM station to connect, and print what it sends.

Start `vardefm sim-pair` first, then this, then hello_send.py.
"""
import socket

cmd = socket.create_connection(("127.0.0.1", 8310))    # commands (station B of sim-pair)
data = socket.create_connection(("127.0.0.1", 8311))   # your bytes
lines = cmd.makefile(newline="\r")                     # every line ends in CR

cmd.sendall(b"MYCALL LB1DK-7\r")                       # use your own call sign
cmd.sendall(b"LISTEN ON\r")

for line in lines:                                     # watch a session come and go
    print(line.strip())
    if line.strip() == "DISCONNECTED":
        break

data.settimeout(0.5)                                   # then collect what arrived
message = b""
try:
    while chunk := data.recv(4096):
        message += chunk
except TimeoutError:
    pass
print(message.decode())

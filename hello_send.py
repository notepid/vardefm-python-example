"""Connect to another VardeFM station and send it one line of text.

Start `vardefm sim-pair` and hello_receive.py first.
"""
import socket

cmd = socket.create_connection(("127.0.0.1", 8300))    # commands (station A of sim-pair)
data = socket.create_connection(("127.0.0.1", 8301))   # your bytes
lines = cmd.makefile(newline="\r")                     # every line ends in CR


def wait(text):
    """Print what the modem says until a line starts with `text`."""
    for line in lines:
        print(line.strip())
        if line.startswith(text):
            return
        if line.startswith("DISCONNECTED"):
            raise SystemExit("The link closed.")


cmd.sendall(b"MYCALL LB1DK\r")                         # use your own call sign
cmd.sendall(b"CONNECT LB1DK LB1DK-7\r")
wait("CONNECTED")

data.sendall(b"Hello from Python, over FM!\n")
wait("BUFFER 0")                                       # the other station has it all

cmd.sendall(b"DISCONNECT\r")
wait("DISCONNECTED")

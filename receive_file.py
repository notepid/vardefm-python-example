"""Wait for VardeFM stations to call, and save the files they send.

    python receive_file.py LB1DK-7 --port 8310

Files go to the `received` folder. Stop with Ctrl-C. See send_file.py for the format.
"""
import argparse
import hashlib
import json
import pathlib

from vardefm import LinkClosed, Modem

ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
ap.add_argument("mycall", help="your call sign")
ap.add_argument("--port", type=int, default=8300, help="the modem's command port")
ap.add_argument("--dir", type=pathlib.Path, default=pathlib.Path("received"))
a = ap.parse_args()
a.dir.mkdir(exist_ok=True)


def read_line(modem, limit=1000):
    line = b""
    while not line.endswith(b"\n"):
        line += modem.read(1)
        if len(line) > limit:
            raise ValueError("No header line: is the other end send_file.py?")
    return line


with Modem(port=a.port) as modem:
    modem.mycall(a.mycall)
    while True:
        print(f"Listening as {a.mycall} ...")
        caller = modem.listen()
        print("Connected:", caller)
        try:
            header = json.loads(read_line(modem))
            content = modem.read(header["size"])
            # Never trust a file name from the air: keep only its last part.
            path = a.dir / pathlib.PurePosixPath(header["name"].replace("\\", "/")).name
            path.write_bytes(content)
            ok = hashlib.sha256(content).hexdigest() == header["sha256"]
            print(f"Saved {path} ({len(content):,} bytes, checksum {'ok' if ok else 'WRONG'})")
            modem.wait_for("DISCONNECTED", 120)
        except LinkClosed as e:
            print("The link closed early:", e)
        except (ValueError, KeyError, TimeoutError) as e:
            print("Giving up on this session:", e)
            modem.abort()

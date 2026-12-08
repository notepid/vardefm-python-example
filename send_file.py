"""Send a file to another VardeFM station.

    python send_file.py LB1DK LB1DK-7 photo.jpg
    python send_file.py LB1DK LB1DK-7 photo.jpg --via LA3DDD     # through a digipeater

The link is a plain stream of bytes, so the two programs need their own way to
say where a file starts and ends. Here: one line of JSON with the name, size
and SHA-256, a newline, and then the file's bytes. receive_file.py reads that.
"""
import argparse
import hashlib
import json
import pathlib
import time

from vardefm import LinkClosed, Modem

ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
ap.add_argument("mycall", help="your call sign")
ap.add_argument("target", help="the station to call")
ap.add_argument("file", type=pathlib.Path)
ap.add_argument("--via", nargs="+", default=[], metavar="DIGI", help="up to two digipeaters")
ap.add_argument("--port", type=int, default=8300, help="the modem's command port")
a = ap.parse_args()

content = a.file.read_bytes()
header = {"name": a.file.name, "size": len(content), "sha256": hashlib.sha256(content).hexdigest()}

with Modem(port=a.port) as modem:
    modem.mycall(a.mycall)
    print(f"Calling {a.target} ...")
    try:
        modem.connect(a.target, via=a.via)
    except LinkClosed:
        raise SystemExit(f"No answer from {a.target}.")
    print("Connected:", *modem.peer)

    start = time.monotonic()
    modem.write(json.dumps(header).encode() + b"\n")
    modem.write(content)
    modem.flush(progress=lambda left: print(f"\r{len(content) - min(left, len(content)):>9,} of {len(content):,} bytes acknowledged", end=""))
    seconds = time.monotonic() - start
    print(f"\nDone in {seconds:.0f} s, {len(content) * 8 / seconds / 1000:.1f} kbit/s")

    modem.disconnect()

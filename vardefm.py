"""A small client for the VardeFM modem (https://github.com/notepid/vardeFM).

VardeFM offers the same TCP interface as VARA FM: a command port (default 8300)
that carries text lines ending in CR, and a data port (command port + 1) that
carries your bytes. This module wraps the two sockets. Standard library only.

    from vardefm import Modem

    modem = Modem(port=8300)
    modem.mycall("LB1DK")
    modem.connect("LB1DK-7")
    modem.write(b"Hello")
    modem.disconnect()          # waits until everything is acknowledged
"""
import queue
import socket
import threading
import time

__all__ = ["Modem", "LinkClosed"]


class LinkClosed(Exception):
    """The session ended (or never started) while we waited for something else."""


class Modem:
    def __init__(self, host="127.0.0.1", port=8300, log=None):
        """Connect to a running modem. `log` is called with every line the modem
        sends, e.g. log=print to watch PTT, BUSY and BUFFER reports."""
        self.cmd = socket.create_connection((host, port))
        self.data = socket.create_connection((host, port + 1))
        self.log = log
        self.connected = False
        self.peer = None          # (caller, called, "NARROW" or "WIDE") while connected
        self.buffer = 0           # bytes queued in the modem and not yet acknowledged
        self._lines = queue.Queue()
        self._rx = bytearray()
        self._rx_cond = threading.Condition()
        self._unreported = False  # written, and no BUFFER report has counted it yet
        threading.Thread(target=self._read_commands, daemon=True).start()
        threading.Thread(target=self._read_data, daemon=True).start()
        time.sleep(0.1)           # let the modem register both sockets

    # ---- the two reader threads ------------------------------------------
    def _read_commands(self):
        try:
            for line in self.cmd.makefile(newline="\r"):
                self._lines.put(line.strip())
        except OSError:
            pass
        self._lines.put(None)     # the modem went away

    def _read_data(self):
        try:
            while chunk := self.data.recv(4096):
                with self._rx_cond:
                    self._rx += chunk
                    self._rx_cond.notify_all()
        except OSError:
            pass

    # ---- command port ----------------------------------------------------
    def send(self, line):
        """Send one command line without waiting for the reply."""
        self.cmd.sendall(line.encode("ascii") + b"\r")

    def next_line(self, timeout=None):
        """The next line from the modem, or None after `timeout` seconds."""
        try:
            line = self._lines.get(timeout=timeout)
        except queue.Empty:
            return None
        if line is None:
            raise ConnectionError("The modem closed the command port")
        if self.log:
            self.log(line)
        if line.startswith("CONNECTED"):
            self.connected, self.peer = True, tuple(line.split()[1:4])
        elif line == "DISCONNECTED":
            self.connected, self.peer = False, None
        elif line.startswith("BUFFER"):
            self.buffer = int(line.split()[1])
            if self.buffer:
                self._unreported = False
        return line

    def wait_for(self, prefix, timeout=None):
        """Read lines until one starts with `prefix` and return it.
        Raises LinkClosed if DISCONNECTED arrives first, TimeoutError on timeout."""
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            left = None if deadline is None else max(0, deadline - time.monotonic())
            line = self.next_line(left)
            if line is None:
                raise TimeoutError(f"No {prefix} from the modem")
            if line.startswith(prefix):
                return line
            if line == "DISCONNECTED":
                raise LinkClosed(f"Disconnected while waiting for {prefix}")

    def command(self, line):
        """Send a command and check that the modem answers OK."""
        self.send(line)
        while True:
            reply = self.next_line(10)
            if reply == "OK":
                return
            if reply == "WRONG" or reply is None:
                raise ValueError(f"The modem refused: {line}")

    def mycall(self, *calls):
        """Set your call sign (up to 5). Needed before connect() or listen()."""
        self.callsign = calls[0]
        self.command("MYCALL " + " ".join(calls))

    # ---- sessions --------------------------------------------------------
    def connect(self, target, via=(), timeout=120):
        """Call `target`, optionally through up to two digipeaters. Returns when
        the session is up; raises LinkClosed if nobody answers (about 17 s)."""
        line = f"CONNECT {self.callsign} {target}"
        if via:
            line += " VIA " + " ".join(via)
        self.command(line)
        self.wait_for("CONNECTED", timeout)

    def listen(self, timeout=None):
        """Wait for another station to call us. Returns its call sign."""
        self.command("LISTEN ON")
        return self.wait_for("CONNECTED", timeout).split()[1]

    def disconnect(self, timeout=600):
        """Close the session once everything written has been acknowledged."""
        self.flush(timeout)
        self.command("DISCONNECT")
        try:
            while self.connected:
                self.wait_for("DISCONNECTED", timeout)
        except LinkClosed:
            pass

    def abort(self):
        """Close at once and throw away anything not yet sent."""
        self.command("ABORT")

    # ---- data port -------------------------------------------------------
    def write(self, data):
        """Queue bytes for the other station. Any byte value is fine."""
        if data:
            self.data.sendall(data)
            self._unreported = True

    def flush(self, timeout=600, progress=None):
        """Wait until the other station has acknowledged everything written.
        `progress` is called with the number of bytes still queued."""
        # A BUFFER 0 that the modem sent just before it read our last write is
        # out of date. The first report after a write counts that write, so
        # wait for a report above zero first, and then for zero.
        deadline = time.monotonic() + timeout
        while self._unreported or self.buffer:
            self.wait_for("BUFFER", max(0, deadline - time.monotonic()))
            if progress:
                progress(self.buffer)

    def read(self, n, timeout=None):
        """Exactly `n` received bytes. Raises LinkClosed if the session ends first."""
        deadline = None if timeout is None else time.monotonic() + timeout
        closed_at = None
        while True:
            with self._rx_cond:
                if len(self._rx) >= n:
                    out = bytes(self._rx[:n])
                    del self._rx[:n]
                    return out
                self._rx_cond.wait(0.05)
                have = len(self._rx)
            while self.next_line(0) is not None:   # keeps self.connected up to date
                pass
            if not self.connected:
                # Data and DISCONNECTED travel on different sockets: after the
                # link closes, give the last bytes half a second to arrive.
                closed_at = closed_at or time.monotonic()
                if time.monotonic() - closed_at > 0.5:
                    raise LinkClosed(f"The link closed with {have} of {n} bytes received")
            if deadline is not None and time.monotonic() > deadline:
                raise TimeoutError(f"Received {have} of {n} bytes")

    def read_available(self):
        """Whatever has been received so far (possibly nothing)."""
        with self._rx_cond:
            out = bytes(self._rx)
            self._rx.clear()
            return out

    def close(self):
        """Close both sockets. The modem aborts any session still open."""
        for s in (self.cmd, self.data):
            try:
                s.close()
            except OSError:
                pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

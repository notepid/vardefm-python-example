# Send data over FM radio from Python with VardeFM

[VardeFM](https://github.com/notepid/vardeFM) is an open-source data modem for FM radios.
It is mostly used with Winlink and BBS programs, but any program can use it: the modem
gives you a reliable stream of bytes to another station, over two TCP sockets.

This repository is a starting point. It needs Python 3.10 or newer and nothing else.

| File | What it does |
|---|---|
| `hello_send.py`, `hello_receive.py` | The shortest working pair: plain sockets, one line of text. Read these first. |
| `vardefm.py` | A small `Modem` class around the two sockets. Copy it into your own project. |
| `send_file.py`, `receive_file.py` | Send any file, with its name and a checksum. |

Video walkthrough: [Send your own data over FM radio with Python and VardeFM](https://youtu.be/zfnRFNgj5zE)

## Try it without radios

Download VardeFM from its [releases page](https://github.com/notepid/vardeFM/releases).
`sim-pair` runs two stations in one program, joined by a simulated FM link:

```sh
vardefm sim-pair --cnr 20
```

Station A is on port 8300 and station B on port 8310. In a second terminal:

```sh
python hello_receive.py
```

and in a third:

```sh
python hello_send.py
```

After about 8 seconds the second terminal prints `Hello from Python, over FM!`.
The first terminal shows every transmission.

Then a file:

```sh
python receive_file.py LB1DK-7 --port 8310
python send_file.py LB1DK LB1DK-7 some_photo.jpg
```

At `--cnr 20` in narrow mode a 24 kB file takes about 35 seconds. Add `--speed 10` to
`sim-pair` if you do not want to wait in real time while you develop.

## How it works

The modem listens on two TCP ports, the same way VARA FM does.

**Command port (8300).** Text lines, each ending in a carriage return (`\r`).

| You send | Meaning |
|---|---|
| `MYCALL LB1DK` | Your call sign. |
| `LISTEN ON` | Accept incoming calls. |
| `CONNECT LB1DK LB1DK-7` | Call a station (your call first). Add `VIA LA3DDD` for a digipeater. |
| `DISCONNECT` | Close the session once everything is acknowledged. |
| `ABORT` | Close at once. |

| The modem sends | Meaning |
|---|---|
| `OK` / `WRONG` | The reply to each command. |
| `CONNECTED LB1DK LB1DK-7 NARROW` | The session is up. |
| `DISCONNECTED` | The session ended, or the call got no answer (after about 17 s). |
| `BUFFER 1234` | Bytes you wrote that the other station has not acknowledged yet. |
| `PTT ON`, `BUSY ON`, `IAMALIVE`, ... | Status. You can ignore these. |

**Data port (8301).** Raw bytes. What one side writes while connected, the other side
reads: in order, complete, and exactly once. The modem handles error correction, resends
and speed.

Three things to know:

1. **It is a stream, not messages.** Two writes can arrive as one read, and one write as
   several. If you send more than one thing, say where each ends: a length first, or a
   newline between them. `send_file.py` sends one line of JSON and then the file.
2. **Wait for `BUFFER 0` before `DISCONNECT`.** That is how you know the other station
   has everything. Use a `BUFFER` report that arrived after your last write.
3. **Keep reading for half a second after `DISCONNECTED`.** The data and the
   `DISCONNECTED` line travel on different sockets, so the last bytes can arrive a
   moment later.

The full description is under "Host interface" in VardeFM's
[PROTOCOL.md](https://github.com/notepid/vardeFM/blob/master/docs/PROTOCOL.md#4-host-interface).

## With real radios

Each station runs its own modem and its own script:

```sh
vardefm modem --audio-in "USB" --audio-out "USB" --ptt cm108
```

Both then use port 8300, so start the receiver with `--port 8300` (the default) and set
`PORT = 8300` in `hello_receive.py`. Radio setup, audio levels and PTT are covered in
VardeFM's [user guide](https://github.com/notepid/vardeFM/blob/master/packaging/README.md).

- Use your own call sign. The examples use `LB1DK` and `LB1DK-7`.
- You need an amateur radio licence to transmit, and your country's rules apply to what
  you send. In most countries that means no encryption and no commercial traffic. The
  connect request carries both call signs.
- Both stations need VardeFM. It does not talk to VARA FM on the air.
- Expect about 0.7 to 7 kbit/s through a mic/speaker connection and up to about
  19 kbit/s through a 9600 data port (`--mode wide`), depending on the signal.

## License

MIT. See [LICENSE](LICENSE).

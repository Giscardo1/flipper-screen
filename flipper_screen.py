#!/usr/bin/env python3
"""flipper-screen: capture the Flipper Zero screen over USB.

Talks to the Flipper's official RPC protocol (the one qFlipper uses) over the
USB serial port, asks for one screen frame, and saves it as a PNG or prints it
as text. No protobuf library needed: the few messages used are encoded by hand.

Usage:
    python3 flipper_screen.py                  # saves flipper_screen.png
    python3 flipper_screen.py out.png --scale 4
    python3 flipper_screen.py --ascii          # prints the screen in the terminal
    python3 flipper_screen.py --port /dev/ttyACM0

Close qFlipper (or any app using the Flipper's serial port) before running.
"""
import argparse
import glob
import sys
import time

import serial  # pyserial

WIDTH, HEIGHT = 128, 64

# --- minimal protobuf helpers -------------------------------------------------

def varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def read_varint(buf, pos):
    shift = result = 0
    while True:
        if pos >= len(buf):
            raise IndexError
        b = buf[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, pos
        shift += 7


def fields(buf):
    """Yield (field_number, wire_type, value) for a protobuf message."""
    pos = 0
    while pos < len(buf):
        key, pos = read_varint(buf, pos)
        num, wt = key >> 3, key & 7
        if wt == 0:
            val, pos = read_varint(buf, pos)
        elif wt == 2:
            ln, pos = read_varint(buf, pos)
            val, pos = buf[pos:pos + ln], pos + ln
        elif wt == 5:
            val, pos = buf[pos:pos + 4], pos + 4
        elif wt == 1:
            val, pos = buf[pos:pos + 8], pos + 8
        else:
            raise ValueError("unsupported wire type %d" % wt)
        yield num, wt, val


def main_msg(command_id, field_num):
    """PB.Main with command_id and one empty sub-message (field_num)."""
    body = b"\x08" + varint(command_id) + varint((field_num << 3) | 2) + b"\x00"
    return varint(len(body)) + body

# PB.Main field numbers (flipperzero-protobuf, flipper.proto)
STOP_SESSION = 19
GUI_START_SCREEN_STREAM = 20
GUI_STOP_SCREEN_STREAM = 21
GUI_SCREEN_FRAME = 22

# --- serial / RPC ----------------------------------------------------------------

def find_port():
    ports = sorted(glob.glob("/dev/cu.usbmodemflip_*") + glob.glob("/dev/serial/by-id/*Flipper*")
                   + glob.glob("/dev/ttyACM*"))
    if not ports:
        sys.exit("No Flipper found: plug it in via USB or pass --port.")
    return ports[0]


def grab_frame(port, timeout=8.0):
    s = serial.Serial(port, 230400, timeout=0.2)
    try:
        s.reset_input_buffer()
        s.write(b"\r\n")
        time.sleep(0.3)
        s.read(s.in_waiting or 1)
        s.write(b"start_rpc_session\r")
        time.sleep(0.5)
        s.read(s.in_waiting or 1)  # command echo
        s.write(main_msg(1, GUI_START_SCREEN_STREAM))
        buf, frame, end = b"", None, time.time() + timeout
        while frame is None and time.time() < end:
            buf += s.read(s.in_waiting or 1)
            while buf:
                try:
                    ln, pos = read_varint(buf, 0)
                except IndexError:
                    break
                if len(buf) < pos + ln:
                    break
                msg, buf = buf[pos:pos + ln], buf[pos + ln:]
                for num, wt, val in fields(msg):
                    if num == GUI_SCREEN_FRAME and wt == 2:
                        for n2, w2, v2 in fields(val):
                            if n2 == 1 and w2 == 2:
                                frame = v2
                if frame is not None:
                    break
        s.write(main_msg(2, GUI_STOP_SCREEN_STREAM))
        time.sleep(0.2)
        s.write(main_msg(3, STOP_SESSION))
        time.sleep(0.2)
    finally:
        s.close()
    if not frame or len(frame) < WIDTH * HEIGHT // 8:
        sys.exit("No screen frame received (is qFlipper open?).")
    return frame


def pixel(frame, x, y):
    return frame[x + (y // 8) * WIDTH] >> (y % 8) & 1


def to_png(frame, path, scale):
    from PIL import Image  # pillow
    img = Image.new("RGB", (WIDTH, HEIGHT), (255, 140, 0))
    px = img.load()
    for x in range(WIDTH):
        for y in range(HEIGHT):
            if pixel(frame, x, y):
                px[x, y] = (0, 0, 0)
    img.resize((WIDTH * scale, HEIGHT * scale), Image.NEAREST).save(path)


def to_ascii(frame):
    rows = []
    for y in range(0, HEIGHT, 2):  # two pixel rows per text line
        line = ""
        for x in range(WIDTH):
            top, bot = pixel(frame, x, y), pixel(frame, x, y + 1)
            line += "█" if top and bot else "▀" if top else "▄" if bot else " "
        rows.append(line.rstrip())
    return "\n".join(rows)


def main():
    ap = argparse.ArgumentParser(description="Capture the Flipper Zero screen over USB.")
    ap.add_argument("output", nargs="?", default="flipper_screen.png", help="PNG file to write")
    ap.add_argument("--port", help="serial port (auto-detected if omitted)")
    ap.add_argument("--scale", type=int, default=5, help="PNG scale factor (default 5)")
    ap.add_argument("--ascii", action="store_true", help="print the screen as text instead of saving a PNG")
    args = ap.parse_args()
    frame = grab_frame(args.port or find_port())
    if args.ascii:
        print(to_ascii(frame))
    else:
        to_png(frame, args.output, args.scale)
        print("Saved", args.output)


if __name__ == "__main__":
    main()

# flipper-screen

Capture the **Flipper Zero screen over USB** from a computer, as a PNG or as text in the terminal.

It uses the Flipper's official RPC protocol (the same one qFlipper uses) to request a single screen frame. The few protobuf messages it needs are encoded by hand, and the PNG is written with the standard library, so the only dependency is `pyserial`.

Useful when you control the Flipper from scripts or from an AI agent (for example through an MCP server) and need to **see what is on the screen**: a menu, an app's results, an error.

![example](docs/example.png)

## Install

```bash
pip install pyserial
```

## Use

```bash
python3 flipper_screen.py                 # writes flipper_screen.png
python3 flipper_screen.py shot.png --scale 4
python3 flipper_screen.py --ascii         # prints the screen with block characters
python3 flipper_screen.py --both          # writes the PNG and prints the text
python3 flipper_screen.py --delay 2       # waits 2 s, e.g. after pressing a key
python3 flipper_screen.py --port /dev/ttyACM0
```

Apps that draw sideways, such as Tetris, are turned upright using the orientation the Flipper sends with each frame.

The port is detected automatically on macOS (`/dev/cu.usbmodemflip_*`) and Linux (`/dev/ttyACM*`).

**Close qFlipper first**: only one program at a time can use the Flipper's serial port.

## How it works

1. Opens the USB serial port and sends `start_rpc_session` to the Flipper CLI.
2. Sends `gui_start_screen_stream_request` and waits for the first `gui_screen_frame` (1024 bytes, 128×64 pixels, 1 bit per pixel, 8 vertical pixels per byte) and its orientation.
3. Stops the stream and the RPC session, so the CLI is free again for other tools.

It only reads the screen: it sends no key presses and changes nothing on the Flipper.

Tested on Flipper Zero with Momentum firmware `mntm-012`, macOS.

## Italiano

Cattura lo schermo del Flipper Zero via USB e lo salva in PNG o lo stampa nel terminale. Usa il protocollo RPC ufficiale (quello di qFlipper). Serve soprattutto quando si comanda il Flipper da script o da un assistente AI e si vuole vedere cosa mostra lo schermo. Raddrizza da solo le app verticali, può salvare immagine e testo insieme (`--both`) e aspettare prima dello scatto (`--delay`). Serve solo `pyserial`. Chiudere qFlipper prima di usarlo.

## License

MIT. Field numbers come from [flipperdevices/flipperzero-protobuf](https://github.com/flipperdevices/flipperzero-protobuf).

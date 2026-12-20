# Deploy the ESP32 controller

Use this guide to update an ESP32-S3 Reverse TFT Feather already running MicroPython.
For a new board, start with [setup](../setup.md). Run these commands from the
`esp32` directory with the project's Python environment active.

## Prepare the update

1. Install the host tools with `python -m pip install -r requirements.txt`.
2. Keep your existing `secrets.py` when upgrading. For a new board, copy
   [secrets_template.py](../../secrets_template.py) to `secrets.py` and
   [configure the sensors](../setup.md#air-quality-sources).
3. Run `python scripts/quality_check.py` to run the host tests and Ruff.
   This step runs locally without a board.

[deploy_manifest.txt](../../deploy_manifest.txt) lists the firmware, libraries
and utilities. Each entry is relative to the current `esp32` directory.
An absent local `secrets.py` leaves the board's copy in place. A local copy
updates the board. A missing or empty manifest or missing required file stops
the update before the script contacts the board.

## Transfer and start

Connect the intended board over USB. Use `python deploy.py` for automatic port
selection. To select the port explicitly, use the name reported on your machine.

| Platform | Example |
| --- | --- |
| macOS | `python deploy.py --port /dev/cu.usbmodem101` |
| Windows | `python deploy.py --port COM5` |
| Linux | `python deploy.py --port /dev/ttyACM0` |

The script creates missing project directories and transfers the listed files.
Files already up to date count as successful. Once every file succeeds,
the script sends `mpremote reset` to start the controller. A
[soft reset from the raw REPL](https://docs.micropython.org/en/latest/reference/reset_boot.html)
skips `main.py`. Check the display or [verify readings in Home Assistant](../setup.md#verify-the-readings)
to confirm the application started.

## Failed transfers

- A failed copy or removal leaves the affected paths in `.failed_files.txt`
  and skips the final reset. Restore missing files or resolve the connection
  problem, then run the printed retry command, for example
  `python deploy.py --port COM5 --retry`.
- A retry requires a nonempty list and every listed file. A successful update
  clears the list.
- If the reset command alone failed after a complete transfer, reconnect the
  board and use `mpremote connect COM5 reset` with your port.

## Other options

| Option | Effect |
| --- | --- |
| `--clean` | Remove each existing project Python file just before replacing it. Cleanup leaves credentials, settings and unrelated files in place. |
| `--list` | List the board's root directory. Like other [mpremote file operations](https://docs.micropython.org/en/v1.25.0/reference/mpremote.html), this can interrupt the running program. Use a normal reset to resume. |
| `--manifest my-files.txt` | Use a different file list. Blank lines and comments starting with `#` are ignored. |
| `--files extra.py` | Include additional local files in the same transfer. |

# tbh-auto

[中文](../index.md)

Taskbar Hero (TBH) automation tool built on the ok-script shell.

## Tasks

- Auto Chest: brown chest -> foreground Space.
- Auto Stash: INVEN FULL -> depot. With the Material Depot (paid DLC, not base game): stash materials first (one "depot < bag" click), then synth; normal depots only (no DLC, at most 2 pages): synth first, then stash into normal depots page by page (number tab 1, 2, ... -> "depot < bag", skipping full pages).
- Auto Synth: cube -> clear -> auto-fill -> merge, poll every second up to 15s, reopen on timeout.

While Auto Chest is enabled it captures frames and shares the chest-area state; Auto Stash / Auto Synth only read it without capturing. If Auto Chest is off, they fall back to their own detection.

See README for configuration and packaging.

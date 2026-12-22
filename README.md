# Home Network Monitor

A small Python tool that watches devices on a home network and sends a Telegram
alert when one goes down or comes back. It uses only the Python standard library.

## Features

- Pings every device in `config.json` at a set interval
- Stores each result in a SQLite database
- Alerts only after several failed pings in a row, so one lost packet is ignored
- Keeps unsent alerts and delivers them when the internet connection returns
- Shows uptime and average delay per device

## Setup

Requires Python 3.9 or newer.

1. Edit `config.json` and add your own devices.
2. Optional, for Telegram alerts: create a bot with @BotFather, copy
   `.env.example` to `.env`, and fill in the bot token and your chat ID.

## Usage

```
python monitor.py               # start monitoring, Ctrl+C to stop
python monitor.py --stats       # show uptime and average delay
python monitor.py --test-alert  # send a test Telegram message
python -m unittest              # run the tests
```

## How it works

```
config.json -> ping each device -> save to SQLite -> state changed? -> Telegram
                    ^                                                     |
                    +-------------- wait interval_seconds <---------------+
```

## Roadmap

- [ ] Discover new devices on the network
- [ ] Web page with uptime charts
- [ ] Docker image

#!/usr/bin/env python3
"""Set up this clone as a Telegram bridge: write .env, find the chat, start a systemd user unit
and an hourly timer that keeps the clone up to date with main.

One clone is one bridge, with its own bot, .env, outbox and unit. Run it again at any time:
what .env already holds is kept unless you pass a new value.
"""
import argparse
import getpass
import glob
import json
import os
import re
import subprocess
import sys
import urllib.error

import bridge

HERE = bridge.HERE
ENV = os.path.join(HERE, ".env")
UNITS = os.path.expanduser("~/.config/systemd/user")
API = "https://api.telegram.org/bot%s/%s"
# File name after the unit's name -> content. The update service must not have this clone as
# its WorkingDirectory: unit_name() finds the bridge's own unit by that line.
UNIT = {".service": """[Unit]
Description=Telegram bridge to firstmate (%(name)s)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=%(here)s
ExecStart="%(python)s" "%(here)s/bridge.py"
Restart=always
RestartSec=5
StandardOutput=append:%(here)s/bridge.log
StandardError=append:%(here)s/bridge.log

[Install]
WantedBy=default.target
""", "-update.service": """[Unit]
Description=Update the Telegram bridge %(name)s from main

[Service]
Type=oneshot
ExecStart=/bin/sh "%(here)s/update.sh" %(name)s
TimeoutStartSec=300
StandardOutput=append:%(here)s/bridge.log
StandardError=append:%(here)s/bridge.log
""", "-update.timer": """[Unit]
Description=Update the Telegram bridge %(name)s every hour

[Timer]
OnCalendar=hourly
RandomizedDelaySec=300

[Install]
WantedBy=timers.target
"""}


def unit_texts(name, here, python):
    if re.search(r'["\\$\n]', here + python):
        sys.exit("The path %s has a character systemd treats specially; move the clone." % here)
    values = {"name": name, "here": here.replace("%", "%%"), "python": python.replace("%", "%%")}
    return {name + suffix: text % values for suffix, text in UNIT.items()}


def unit_name(wanted):
    """The unit for this clone. One clone must not run twice, nor take another clone's unit."""
    owners = {}
    for path in glob.glob(os.path.join(glob.escape(UNITS), "*.service")):
        with open(path, errors="replace") as fh:
            m = re.search(r"^WorkingDirectory=(.*)$", fh.read(), re.M)
        owners[os.path.basename(path)[:-len(".service")]] = m and m[1].replace("%%", "%")
    mine = next((n for n, where in owners.items() if where == HERE), None)
    if mine and wanted and wanted != mine:
        sys.exit("This clone already runs as %s; leave out --name." % mine)
    name = mine or wanted or os.path.basename(HERE)
    if not re.fullmatch(r"[\w.-]+", name):
        sys.exit("%r cannot be a unit name; choose one with --name." % name)
    if name in owners and not mine or owners.get(name + "-update"):
        sys.exit("The unit %s belongs to something else; choose another name with --name." % name)
    return name


def telegram(token, method, wait=0):
    try:
        return json.loads(bridge.fetch(API % (token, method), timeout=wait + 15))["result"]
    except urllib.error.HTTPError as e:
        sys.exit("Telegram refused %s (HTTP %d): %s" % (method.split("?")[0], e.code, e.body[:300]))
    except (OSError, ValueError) as e:
        sys.exit("Could not reach Telegram: %s" % e)


def find_chat(token, bot):
    """The chat id of whoever the user confirms. The accepted message stays unread on
    Telegram's side, so the bridge answers it when it starts."""
    print("In Telegram, open https://t.me/%s and press Start. Waiting..." % bot, flush=True)
    offset, refused = 0, set()
    while True:
        for upd in telegram(token, "getUpdates?timeout=50&offset=%d" % offset, wait=50):
            offset = upd["update_id"] + 1
            chat = upd.get("message", {}).get("chat", {})
            if chat.get("type") != "private" or chat["id"] in refused:
                continue
            who = " ".join(filter(None, (chat.get("first_name"), chat.get("last_name"),
                                         "@" + chat["username"] if chat.get("username") else "")))
            # A stranger can find a new bot, and whoever is accepted commands firstmate.
            if input("Message from %s. Is that you? [y/N] " % who).strip().lower() in ("y", "yes"):
                return chat["id"]
            refused.add(chat["id"])


def write_env(values):
    """Fill values into .env, or into a copy of .env.example, leaving other lines alone."""
    with open(ENV if os.path.exists(ENV) else os.path.join(HERE, ".env.example")) as fh:
        text = fh.read()
    for key, value in values.items():
        line = "%s=%s" % (key, value)
        text, found = re.subn(r"^[ \t]*%s[ \t]*=.*$" % key, lambda _: line, text, flags=re.M)
        if not found:
            text = text.rstrip("\n") + "\n" + line + "\n"
    fd = os.open(ENV, os.O_WRONLY | os.O_CREAT, 0o600)
    os.fchmod(fd, 0o600)  # before the token goes in
    with open(fd, "w") as fh:
        fh.truncate()
        fh.write(text)


def main():
    if sys.version_info < (3, 12):
        sys.exit("The bridge needs Python 3.12 or newer; this is %s." % sys.version.split()[0])
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--home", help="your firstmate checkout (FM_HOME)")
    p.add_argument("--chat-id", type=int, help="skip finding the chat from your first message")
    p.add_argument("--name", help="unit name (default: this folder's name)")
    p.epilog = "The bot token is asked for, or read from the variable FM_TG_BOT_TOKEN."
    args = p.parse_args()
    have = bridge.load_env(ENV)
    name = unit_name(args.name)

    home = args.home or have.get("FM_HOME") or input("Folder of your firstmate checkout: ").strip()
    home = os.path.abspath(os.path.expanduser(home))
    if not os.path.isfile(os.path.join(home, "bin", "fm-inbox.sh")):
        sys.exit("%s is not a firstmate checkout: it has no bin/fm-inbox.sh." % home)
    token = (os.environ.get("FM_TG_BOT_TOKEN") or have.get("FM_TG_BOT_TOKEN")
             or getpass.getpass("Bot token from @BotFather (not shown): ")).strip()
    if not re.fullmatch(r"\d+:[\w-]+", token):
        sys.exit("That is not a bot token; it looks like 123456:ABC-def.")
    bot = telegram(token, "getMe")["username"]
    chat = args.chat_id or have.get("FM_TG_CHAT_ID") or find_chat(token, bot)

    units = unit_texts(name, HERE, sys.executable)
    write_env({"FM_TG_BOT_TOKEN": token, "FM_TG_CHAT_ID": chat, "FM_HOME": home})
    os.makedirs(bridge.OUTBOX, exist_ok=True)
    os.makedirs(UNITS, exist_ok=True)
    for file, text in units.items():
        with open(os.path.join(UNITS, file), "w") as fh:
            fh.write(text)
    for step in (["daemon-reload"], ["enable", name], ["restart", name],
                 ["enable", "--now", name + "-update.timer"]):
        if subprocess.run(["systemctl", "--user", *step]).returncode:
            sys.exit("`systemctl --user %s` failed; .env and the units are written." % " ".join(step))
    print("@%s now runs as the unit %s, updated from main every hour.\nOutbox: %s\nOptional features: edit %s, then "
          "`systemctl --user restart %s`.\nTo keep it running while you are logged out: "
          "`loginctl enable-linger`." % (bot, name, bridge.OUTBOX, ENV, name))


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nStopped.")

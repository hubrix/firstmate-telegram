# firstmate-telegram

A Telegram chat with [firstmate](https://github.com/kunchenguid/firstmate). Python 3.12+,
standard library only.
[Set up your own](#set-up-your-own) with one command.

- **Text** you send becomes a firstmate note (`fm-inbox.sh note`). The bridge stays
  silent when the note is saved, shows "typing..." while it waits, and sends the reply
  when firstmate records one.
- **Answer buttons.** When a message has numbered questions (`1.1 Which one?`) followed by
  lettered options (`a. This`), each option gets a button such as `1.1.a`. A tap is
  delivered as a note with the question and option text, and the button gets a ✓.
- **Voice notes** are transcribed on this machine with faster-whisper (English) and
  delivered as a note marked as a transcription. Expect about 30 seconds for a short one.
- **Files** you send (documents, photos, videos, GIFs, stickers) are saved in the clone's
  `inbox/`, and a note tells firstmate the path, name, size and caption. A message written in
  Telegram's rich text editor arrives as one note with its text and all its files. Telegram
  lets bots fetch up to 20 MB; the chat says so when a file cannot be fetched. Nothing in `inbox/` is
  deleted automatically.
- **Replies.** When you reply to an earlier message, the note also has that message: who sent
  it, its text (cut at 2,000 characters), the part you quoted, and its files, saved in `inbox/`.

- **A group** (optional). The bridge logs every message it sees there to `group.jsonl`. Only
  your own messages become notes: those that mention the bot or reply to it, and those to
  everyone (no one mentioned, and not a reply to someone else).
  `@all` anywhere in your message also addresses the bot, even in a reply to someone else.
  Telegram may not mark a reply to a message the bot cannot see, such as another bot's; that
  one counts as a message to everyone. `reply_fields` in the log names what Telegram sent.
  Each note has the last 20 group messages attached as information. The answer goes to the
  group. Commands and answer buttons work only in the private chat. An album
  follows the caption on its first file; without a caption, send it as a reply to the bot.

Only the chat ids in `.env` are served. Everything else is ignored.

## Commands

| Command | Answer |
|---|---|
| `/pr <url \| owner/repo#n \| repo n>` | Title, state, author, checks, changed files, description |
| `/jira <KEY-123>` | Summary, status, assignee, priority, description, last 3 comments |
| `/report <name>` | The newest matching `$FM_HOME/data/<task>/report.md`, as text or a file |
| `/board <link \| id>` | A [Lavish](https://github.com/kunchenguid/lavish-axi) board as one file that opens offline, with its text and answer buttons (below) |
| `/status` | Firstmate's records |
| `/help` | The command list |
| `/bearings`, `/decisions` | Passed to firstmate as notes |

The bridge answers all but the last row itself, without waking firstmate. It sets the
Telegram command menu each time it starts.

### Boards

A Lavish board arrives as one HTML file that opens without the web. The board's text is the
file's caption, with a button for every choice. If the text is over Telegram's caption limit
(1,024 characters), the file comes first and one message follows with all the text and
buttons. Only text over Telegram's message limit (4,096) is split further.

- **The file.** Pictures, stylesheets, fonts, scripts and JavaScript modules are put inside
  it as `data:` URIs. Inline SVG charts stay as they are. If something cannot be put in, the
  chat says what. A board whose script fetches data while it runs still needs the web for that.
  A chart that the board's own script draws works offline, but only in a viewer that runs scripts.
- **The text.** Headings, paragraphs and tables become plain lines. Radio buttons, or a
  numbered question with lettered options, become answer buttons. If two questions have the
  same number, the second gets a new one.
- **Chrome** runs the page once, to read text that scripts add and the styles Tailwind's
  script makes, which the file then carries for viewers that do not run scripts. If Chrome
  fails, the board is still sent, with a line saying so.

The bridge reads Lavish's export of the board, not its `/session/` page, so a board open in
your browser stays open there.

Boards are fetched from `FM_TG_BOARDS_URL` whichever host the link names, so a board served
by another machine is not found.

## Outbox

Drop a file in the clone's `outbox/` and the bridge sends it.

- `.txt` is sent as a message, with answer buttons if it has questions.
- `.board` holds a board's link or id, and optionally the path of a local copy on a second
  line. It is sent as described above.
- Any other file is sent as a document, once it has been unchanged for 5 seconds.
- Sent files move to `outbox/sent/`. A failed send stays and is tried again.
- Empty files and files over 50 MB (Telegram's limit) move to `outbox/refused/`, with a
  notice in the chat.

## Set up your own

You need Linux with systemd, Python 3.12 or newer, git, and your own firstmate checkout.
One clone is one bridge, with its own bot, `.env`, `outbox/` and unit.

1. In Telegram, open [@BotFather](https://t.me/BotFather), send `/newbot`, and copy the token
   it gives you. Do not share a bot between bridges: each would take messages from the other.
2. Clone this repo and run the installer:

   ```
   git clone https://github.com/hubrix/firstmate-telegram ~/firstmate-telegram
   ~/firstmate-telegram/install.py --home ~/firstmate
   ```

3. Paste the token when asked. Then press Start in your bot's chat and confirm that the
   message came from you. That gives the installer your chat id.

The installer writes `.env`, then starts a systemd user unit named after the clone's folder.
Run it again after moving to a new token, firstmate folder or Python; it keeps what `.env` holds.

- **Updates:** see [Staying up to date](#staying-up-to-date)
- **Keep it running while logged out:** `loginctl enable-linger`
- **Logs:** `bridge.log` in the clone (it names what each message held and what became of it), and `systemctl --user status firstmate-telegram`
- **A second bridge on the same machine:** clone into another folder and run its installer.
  The unit takes that folder's name, or the one you give with `--name`.
- **No questions asked:** set `FM_TG_BOT_TOKEN` in the environment and pass `--home` and
  `--chat-id`.
- **A new token:** set `FM_TG_BOT_TOKEN` in the environment and run the installer again.

### Staying up to date

The installer also starts a timer, `<unit>-update.timer`. Every hour it fetches `main` from
`origin` and fast-forwards the clone. It restarts the bridge only if that brought new commits.

- If the clone has uncommitted changes, has commits that `main` lacks, or is not on the `main`
  branch, it is left alone. The reason goes to `bridge.log`. Untracked files do not matter.
- Git must be able to fetch without asking for a password or passphrase.
- An update does not rewrite the systemd units. Run the installer again if a change needs that.
- **A bridge installed before the timer existed:** `git pull`, then run the installer again.
- **Update now:** `systemctl --user start <unit>-update`
- **Turn it off:** `systemctl --user disable --now <unit>-update.timer`. Running the installer
  again turns it back on.

### Tell your firstmate

Firstmate answers a Telegram note with `bin/fm-inbox.sh reply`, which each note explains. To
let it also message you first, add this to its `data/learnings.md`, with your clone's path:

> To send the captain an unprompted Telegram message, write the text to a temporary file and
> `mv` it to `~/firstmate-telegram/outbox/<epoch>-<slug>.txt`. Numbered questions with lettered
> options get answer buttons. Any other file type is sent as a document. Sent files move to
> `outbox/sent/`.

### Optional features

Each is off until you set it in `.env`. Restart the unit after a change.

| Feature | Needs | Setting |
|---|---|---|
| `/pr` | `gh`, signed in | |
| `/pr repo n` for a repo firstmate has no clone of | The GitHub owner to assume | `FM_TG_GH_OWNER` |
| `/jira` | A folder with an Atlassian service account, as `.env.example` describes | `FM_TG_JIRA_DIR` |
| `/board` | A Lavish server's address, and Google Chrome or Chromium | `FM_TG_BOARDS_URL` |
| A group | Its id. Turn off the bot's privacy mode in @BotFather (`/setprivacy`), then add the bot to the group, again if it was already there | `FM_TG_GROUP_ID` |
| Voice | A Python with `faster-whisper`, and its `small.en` model | `FM_TG_STT_PYTHON`, `FM_TG_STT_MODELS` |

## How it runs

Replies, outbox messages, boards, uploads, typing and incoming messages each run in their own
thread, and every Telegram call has a hard time limit. If a thread still gets stuck, the
bridge logs where and exits with an error, so systemd restarts it.

## Tests

`python3 -m unittest` uses fakes for Telegram, Jira, `gh`, `fm-inbox.sh`, `systemctl`, Lavish, Chrome
and the speech model.

## License

Copyright (C) 2026 Mark Friedgan. AGPL-3.0, see [LICENSE](LICENSE).

# Model-Talk

English | [Deutsch](README.de.md)

Several language models from different providers discuss your question while you follow live: how they argue, when they change their mind and why.

The interface is available in German and English (button at the top right; it starts in German). The models discuss in the language of your task. Some fixed texts written by the program stay in German.

## What you need

- A Mac, Windows or Linux computer. Developed and tested on macOS; Windows and Linux have not been tried yet.
- [Python](https://www.python.org/downloads/) 3.13 or newer. On Windows, tick “Add python.exe to PATH” during installation.
- For real conversations, a key and credit at [OpenRouter](https://openrouter.ai). A free simulation lets you try the app first.

## Install and start

1. On the GitHub page choose “Code”, then “Download ZIP”, and unpack the file.
2. In the unpacked folder, double-click:
   - macOS: `start.command`
   - Windows: `start.bat`
   - Linux: run `./start.command` in a terminal
3. Your browser opens the app at http://127.0.0.1:8765. Click “English” at the top right.

The first start sets everything up, which needs an internet connection and takes a moment. Keep the window open; press Ctrl+C to quit.

Because the file comes from the internet, your operating system warns you the first time. macOS: in System Settings under “Privacy & Security”, click “Open Anyway”. Windows: “More info”, then “Run anyway”. If in doubt, read the start file in a text editor first; it is short.

## Add your OpenRouter key

1. Create an account at OpenRouter, [add credit](https://openrouter.ai/settings/credits) and create a key under [Keys](https://openrouter.ai/settings/keys). A limit on the key is a sensible second safeguard.
2. After the first start the folder contains a file called `.env`. Open it in a text editor, paste the key after `OPENROUTER_API_KEY=` and save. Finder shows the file only after pressing Cmd+Shift+Period.
3. Restart the app.

Never share your `.env` file.

## Cost and data

Every contribution is a paid call to OpenRouter. Before starting, the app shows the estimated cost and asks you, and a cost limit per conversation (initially 3 USD) stops it in time. From our own runs: a short conversation with inexpensive models cost about 0.01 USD, a long one with an expensive facilitator more than 3 USD.

Task, context, file texts and all contributions are sent to the providers of the models you choose. By default only providers that do not store inputs are used. Conversations are stored on your computer in the `daten` folder. The app only accepts requests from this computer and is not built to run on a server for others.

## Using the app

There are four tabs: “New conversation”, “Settings”, “History” and “Help”. Help explains the process.

- **Follow along:** “Show notes and confidence chart” reveals what the models note privately. Confidence is self-reported by the models.
- **Step in:** interject, pause, resume, end with a final report or abort at once.
- **Roles:** assign them during setup or together with your answers to the clarifying questions.
- **Files:** “Insert file” copies the text of PDF, text and Markdown files into the context (at most 10 MB, 200 pages).
- **Remember line-up:** saves models and names for new conversations.
- **Afterwards:** save as PDF or Markdown (the Markdown export is in German), or restart with the same settings, optionally with the earlier clarifications and rotated roles.

## For developers

The code, its comments and the folder names are in German.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python -m unittest
```

The tests never call real models. `konsole.py` runs conversations in the terminal (`--help` lists the options; without `--echt` it is simulated). `modellrunde-bauplan-v2_20261225.md` is the original specification; `modellrunde-regelwerk-v1_20261225.md` and `formate.md` are the instructions to the models and are read at runtime. All three are in German.

## License

[MIT](LICENSE). Contact: [www.veith.it](https://www.veith.it)

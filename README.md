# PostStori — The Project Game

A local, 1–4 player pass-and-play board game. The app uses Flask, Python, and HTML/CSS. It includes the supplied PostStori logo.

## Run it in VS Code on Windows

Open this folder in VS Code, then run these commands in its terminal. Install Python 3.11 or newer if the `py` command is unavailable.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open [PostStori](http://127.0.0.1:5000/) in a browser. Press Ctrl+C in the terminal to stop the app. To test it, run `.\.venv\Scripts\python.exe -m unittest -v`.

## Play

Choose 🇫🇷 FR or 🇬🇧 EN on the setup screen. The selected language applies throughout the game and is stored with the active save. Games saved before localization continue in English.

Choose one to four players and four industries. Short Game takes one project per industry (four total). Full Game takes two per industry (eight total) and unlocks each second project when the first is complete. Roll, look at the die in the center, then press Continue to move. Use your moves to draw a random skill, build, or trade. When you finish your moves, the next player takes the bottom seat automatically.

Open another player's Skills list and pick the card you want. Offer one of your own cards or offer coins. An ordinary trade, gift, or purchase offer uses one move when sent. On a Swap Skills space, choose one card to give and one to take. The swap is free and does not require approval.

When someone offers to buy a skill, the seller can accept, decline, counter with a different price, or propose building a project using that skill. The buyer gets a final yes or no. An accepted build counter uses the original offer's move, puts the cards straight into the project, and leaves both coin balances unchanged.

Every project takes two different skills from its field, one Money Skill, and one Management Skill. One player can supply all four, or two players can combine their cards with the partner's approval. An approved build finishes the project in one move and gives each contributor one ownership star per card. The four cards stay on the finished project.

On a Build Together offer, the partner can counter with a different ownership split if the two hands can supply the required cards in that split. The active player has a final yes or no. Accepted build counteroffers count toward Best Negotiator.

After each full round, every player earns one coin for playing and one more for each star they own on a finished project. Players can offer coins for a star in a project they already share. Buying the star transfers future income and leaves the skill and its contribution credit with the project.

When an industry finishes its last project, its unused specialized skills leave every hand and the draw supply. This happens after the first project in Short Game and after the second in Full Game. General skills stay available for other industries.

The app saves one active game on this computer. Refreshing or restarting the app resumes the current turn and any choice in progress. Choose End Game and confirm to see results early. The active save is deleted at completion or confirmed early ending. Results include coin balances and prizes, and stay available until you start a new game or stop Flask.

## Playtest controls

In PowerShell, set `$env:POSTSTORI_DEV = '1'` before running the app. This adds an optional seed at setup and a separate playtest panel for moving the active player, giving a supply card, creating a shared project, triggering an eligible event, and advancing the round. Every save checks card, project, ownership, and Life Event deck invariants. Set the variable to `0` for normal play.

## GitHub and Render

Use this folder as the root of a GitHub repository. Connect the repository to a Render Python Web Service with these settings.

| Setting | Value |
| --- | --- |
| Build command | `pip install -r requirements.txt gunicorn` |
| Start command | `gunicorn --workers 1 --bind 0.0.0.0:$PORT app:app` |
| Persistent disk mount | `/var/data` |
| Environment variable | `POSTSTORI_SAVE=/var/data/active.json` |

The disk requires a paid web service. It preserves the active JSON save through restarts and redeploys without a database. A free service can run the app, but its temporary save can disappear on a restart, redeploy, or idle spin-down. Each deployment serves one shared game. Anyone with access to an unprotected deployment can open and act on that game. [Render Flask guide](https://render.com/docs/deploy-flask) · [Persistent disks](https://render.com/docs/disks)

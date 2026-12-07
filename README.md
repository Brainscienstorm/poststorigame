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

Choose one to four players. Short Game takes one project in each of four industries. In Long Game choose one to four industries and two, three, or four projects per industry. Each project unlocks the next in its industry. Roll, watch the die, and the token moves automatically. You can take up to two different actions. Draw, Build, and Trade can each be used once per turn. Back and Cancel are free before you confirm a choice. Pass ends your turn.

Long Game starts with 8, 10, or 12 specialized cards per industry for a goal of 2, 3, or 4 projects. Each industry includes two specialized cards per planned project and one fixed spare of each of its four skills. The draw order is shuffled. It also adds one Money and one Management card per planned project, plus one spare of each type per selected industry.

The board has four Life Event spaces. Repairs occur through industry-specific Life Event cards and cost one coin per star in the affected industry, up to the player's current balance. Tax Season is off by default. When enabled it collects progressive taxes on complete groups of ten coins at the end of each player's turn, before any round Payday.

Choose Celebration for at most one earned trophy per player or Competitive for all earned trophies and category rankings.

Open another player's Skills list and pick the card you want. Offer one of your own cards or offer coins. An ordinary trade, gift, or purchase offer uses one move when sent. On a Swap Skills space, choose one card to give and one to take. The swap is free and does not require approval.

When someone offers to buy a skill, the seller can accept, decline, counter with a different price, or propose building a project using that skill. The buyer gets a final yes or no. An accepted build counter uses the original offer's move, puts the cards straight into the project, and leaves both coin balances unchanged.

Every project takes two different skills from its field, one Money Skill, and one Management Skill. One player can supply all four, or two players can combine their cards with the partner's approval. An approved build finishes the project in one move and gives each contributor one ownership star per card. The four cards stay on the finished project.

On a Build Together offer, the partner can counter with a different ownership split if the two hands can supply the required cards in that split. The active player has a final yes or no. Accepted build counteroffers count toward Best Negotiator.

After each full round, every player earns one coin for playing and one more for each star they own on a finished project. Players can offer coins for a star in a project they already share. Buying the star transfers future income and leaves the skill and its contribution credit with the project.

When an industry finishes its last project, its unused specialized skills leave every hand and the draw supply. General skills stay available for other industries.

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

"""French presentation for the English rules engine and its saved messages."""
import re
from functools import partial


LANGUAGES = ('en', 'fr')

# These names are presentation only. Game fields and cards retain their original IDs.
FRENCH = dict(line.split('|', 1) for line in """
The Project Game|Le jeu des projets
How to Play|Comment jouer
How to Play PDF opens in a new tab|Le guide Comment jouer en PDF s’ouvre dans un nouvel onglet
Every skill can build a story!|Avec tes talents, tout devient possible !
Choose a player|Choisis un joueur
Human player|Joueur humain
Computer|Ordinateur
Computer play style|Style de jeu de l’ordinateur
Collaborative|Collaboratif
Competitive|Compétitif
Play style position {position} of 5|Position du style de jeu {position} sur 5
Choose a position for the computer player.|Choisis une position pour le joueur d’ordinateur.
{name} is choosing…|{name} fait son choix…
Show next computer move|Voir le prochain coup de l’ordinateur
Wait for the computer to finish its move.|Attends que l’ordinateur termine son coup.
It is your turn.|C’est à toi de jouer.
Easy|Facile
Medium|Moyen
Hard|Difficile
Recent computer moves|Dernières actions de l’ordinateur
Choose a listed computer player.|Choisis un joueur d’ordinateur dans la liste.
Keep at least one human player.|Garde au moins un joueur humain.
Computer turn could not finish.|L’ordinateur n’a pas pu terminer son tour.
Learning Mode|Mode apprentissage
Pass|Passer
Tax Season|Saison des impôts
About Tax Season|À propos de la saison des impôts
When on, players with enough coins pay tax at the end of their turn. The first 10 coins are tax-free, and higher amounts have higher rates.|Quand cette option est activée, les joueurs qui ont assez de pièces paient un impôt à la fin de leur tour. Les 10 premières pièces sont exemptées, puis le taux augmente par tranches.
Example: If you have 60 coins, you pay 6 and keep 54. When off, there is no tax.|Exemple : si tu as 60 pièces, tu en paies 6 et tu en gardes 54. Si l’option est désactivée, il n’y a pas d’impôt.
Trophy Mode|Mode des trophées
About Trophy Mode|À propos du mode des trophées
A good fit for younger players. Each player can earn one trophy, and trophy titles are shared out among eligible players.|Ce mode convient aux plus jeunes. Chaque joueur peut gagner un seul trophée. Les différents titres sont répartis entre les joueurs qui les ont mérités.
Suggested for ages 12 and up. See rankings in each category. One player can win several trophies.|Conseillé à partir de 12 ans. Découvre le classement dans chaque catégorie. Un joueur peut gagner plusieurs trophées.
Both modes play and score the same way.|Les règles et les scores sont les mêmes dans les deux modes.
Celebration|Célébration
Competitive|Compétition
At most one trophy per player|Un trophée maximum par joueur
All earned trophies and rankings|Tous les trophées et les classements
Rank {rank}|Rang {rank}
Choose a trophy mode.|Choisis un mode de trophées.
You already used this action this turn.|Tu as déjà utilisé cette action ce tour-ci.
Bonus Draw!|Pioche bonus !
Equipment Breakdown|Panne de matériel
School Repairs|Réparations à l’école
Factory Repairs|Réparations à l’usine
Roof Repairs|Réparation du toit
Clinic Repairs|Réparations à la clinique
Tractor Repairs|Réparation du tracteur
Airplane Repairs|Réparation de l’avion
On|Activé
Off|Désactivé
Your options|Tes options
Rules & Goal|Règles et objectif
Roll the die to start your turn.|Lance le dé pour commencer ton tour.
The die tells you how many spaces to move. Choose Continue to move.|Le dé indique de combien de cases avancer. Choisis Continuer pour avancer.
Follow the rule on the space you landed on.|Suis la règle de la case où tu es arrivé.
Draw a random skill.|Pioche une carte au hasard.
Trade cards or make an offer.|Échange des cartes ou fais une offre.
Open Build to see which cards you still need.|Ouvre Construire pour voir les cartes qui te manquent.
You can build alone: {projects}|Tu peux construire seul : {projects}
You can offer to build together: {projects}|Tu peux proposer de construire ensemble : {projects}
Finish one project in each of the four industries in Short Game, or two in each in Full Game.|En partie courte, terminez un projet dans chacun des quatre domaines. En partie complète, terminez-en deux par domaine.
Roll and follow the rule on your space. Then use your moves to draw, build or trade. You can hold up to six cards.|Lance le dé et suis la règle de ta case. Utilise ensuite tes actions pour piocher, construire ou échanger. Tu peux garder jusqu’à six cartes.
A project needs two different skills from its industry, one Money Skill and one Management Skill. Build alone or with a partner. Each card you contribute earns one star.|Pour un projet, il faut deux compétences différentes du même domaine, une carte Financement et une carte Organisation. Construis seul ou avec un partenaire. Chaque carte apportée te rapporte une étoile.
After everyone takes a turn, you earn one coin for playing and one per star you own. You can offer coins for a skill or a star in a project you share.|Une fois que tout le monde a joué, tu gagnes une pièce pour ta participation et une par étoile que tu possèdes. Tu peux proposer des pièces pour une carte ou une étoile dans un projet partagé.
Choose a card to return. Then you can draw.|Choisis une carte à rendre. Ensuite, tu peux piocher.
Choose one of the two cards to keep. The other goes back.|Choisis l’une des deux cartes à garder. Rends l’autre.
The buttons below show how you can respond. Read the offer before you choose.|Les boutons ci-dessous indiquent tes réponses possibles. Lis l’offre avant de choisir.
Enter the number of coins you want to offer, then send it or cancel.|Indique le nombre de pièces que tu proposes, puis envoie ton offre ou annule.
Choose from the options below.|Choisis parmi les options ci-dessous.
Choose your language|Choisis ta langue
How many players?|Combien de joueurs ?
Player|Joueur
Name|Prénom
Your name|Ton prénom
Character|Personnage
Bee|Abeille
Fly|Mouche
Beetle|Scarabée
Ladybug|Coccinelle
Choose 4 Big Projects|Choisis 4 types de projets
Choose up to 4 industries|Choisis jusqu’à 4 domaines
Choose one to four industries.|Choisis entre un et quatre domaines.
Enter the players’ names and choose your industries.|Écris les prénoms et choisis les domaines.
How long do you want to play?|Quelle durée de partie veux-tu ?
Short Game|Partie courte
Full Game|Partie complète
Long Game|Partie longue
Up to 4 projects per industry|Jusqu’à 4 projets par domaine
Projects per industry|Projets par domaine
{count} projects per industry|{count} projets par domaine
More projects give you more chances to build together, buy shares, and sell shares. The game also takes longer.|Plus de projets, c’est plus d’occasions de construire ensemble, d’acheter des parts et d’en revendre. La partie dure aussi plus longtemps.
Finish {count} project(s) in each chosen industry to win together.|Terminez {count} projet(s) dans chaque domaine choisi pour réussir ensemble.
Choose Short Game or Long Game.|Choisis une partie courte ou longue.
Choose 2, 3, or 4 projects per industry.|Choisis 2, 3 ou 4 projets par domaine.
1 per industry · 4 projects|1 par domaine · 4 projets
2 per industry · 8 projects|2 par domaine · 8 projets
Enter the players’ names and choose four projects.|Écris les prénoms et choisis quatre types de projets.
Start Game|Commencer la partie
New Game|Nouvelle partie
You built all {count} projects!|Bravo ! Les {count} projets sont terminés !
Finished in {count} turns.|Partie terminée en {count} tours.
Game ended early|Partie arrêtée en cours de jeu
Here’s what you accomplished in {count} turns.|Voici ce que vous avez accompli en {count} tours.
Your turn|À toi de jouer
{name}’s turn|Au tour de {name}
{count} move left|Il te reste {count} action
{count} moves left|Il te reste {count} actions
{count} skills|{count} carte(s)
{done} / {total} built|{done} / {total} construits
Skills|Compétences
For all projects|Pour tous les projets
All Big Projects|Tous les projets
No free skills yet.|Aucune carte en main.
Ask {name} for {skill}|Demander « {skill} » à {name}
🎲 Roll|🎲 Lancer
🃏 Draw|🃏 Piocher
🧱 Build|🧱 Construire
🤝 Trade|🤝 Échanger
Game History|Historique
Turn|Tour
End Game|Terminer
End this game and see the results so far?|Arrêter la partie et voir les résultats ?
Yes, end this game|Oui, terminer
🪙 Payday|🪙 Jour de paie
{name} earned {amount} coins · 1 for playing + {stars} for stars|{name} reçoit {amount} pièce(s) · 1 pour le tour + {stars} pour les étoiles
PostStori board|Plateau de PostStori
Square|Case
Start|Départ
Get a Skill|Pioche une carte
Lose a Skill|Perds une carte
Swap Skills|Échange de cartes
Change Plans|Change de plan
Life Event|Événement
Life Event Card|Carte Événement
⚡ Life Event Card|⚡ Carte Événement
Neutral|Case neutre
Project|Projet
Complete · unused skills out of play|Terminé · cartes inutilisées retirées
{count} of {total} skills added|{count} carte(s) sur {total} ajoutée(s)
{field} skills include {skills}.|Compétences du domaine « {field} » : {skills}.
Built by {name}|Carte de {name}
{count} of {total} ★|{count} ★ sur {total}
Project {number} ownership|Parts du projet {number}
Missing skill|Carte manquante
Open slot|Place libre
Die|Dé
Die shows {number}|Le dé indique {number}
Continue|Continuer
Coins|Pièces
Skills needed to build|Compétences pour construire
What you need|Ce qu’il te faut
You have {skills}|Tu as : {skills}
{count} to find|{count} à trouver
{field} skills|Compétences du domaine « {field} »
You’re ready to build!|Tu peux construire !
You and a partner have the skills to build together.|Avec un partenaire, vous avez les cartes nécessaires.
Collect all four skills or find a partner with the skills you need.|Réunis les quatre cartes ou cherche un partenaire qui a celles qui te manquent.
Stars in finished projects|Étoiles dans les projets terminés
Projects built together|Projets construits à plusieurs
Distinct skills + fields|Compétences et domaines différents
Builder points|Points de construction
Coins at the end|Pièces à la fin
Accepted counteroffers|Contre-offres acceptées
Counteroffers sent|Contre-offres envoyées
Team Player points|Points d’esprit d’équipe
{offers} initial offers + {builds} shared builds|{offers} offres initiales + {builds} projets partagés
Projects and skills|Projets et compétences
Contributed {skills}|Cartes apportées : {skills}
Biggest Owner|Plus de parts
Best Team Player|Meilleur esprit d’équipe
Skill Explorer|Exploration des compétences
Best Builder|Construction
Most Coins at the End|Plus de pièces à la fin
Best Negotiator|Négociation
Project champion|Champion des projets
Bakery|Boulangerie
School|École
Car Factory|Usine automobile
House|Maison
Clinic|Clinique
Farm|Ferme
Airplane|Avion
General Skills|Compétences générales
Money Skill|Financement
Management Skill|Organisation
Making Batter|Préparation de la pâte
Using the Oven|Utilisation du four
Measuring Ingredients|Dosage des ingrédients
Decorating|Décoration
Reading|Lecture
Writing|Écriture
Math|Maths
Teaching|Enseignement
Designing Cars|Dessin de voitures
Building Engines|Fabrication de moteurs
Putting Cars Together|Assemblage de voitures
Testing Cars|Essais de voitures
Planning Houses|Plans de maisons
Building Walls|Construction de murs
Plumbing|Plomberie
Electricity|Électricité
Caring for Patients|Soins aux patients
Checking Health|Examens de santé
Giving Treatment|Administration des traitements
Using Medical Tools|Utilisation du matériel médical
Planting|Plantation
Watering|Arrosage
Caring for Animals|Soins aux animaux
Harvesting|Récolte
Designing Airplanes|Dessin d’avions
Building Wings|Fabrication d’ailes
Testing Airplanes|Essais d’avions
Accept|Accepter
Decline|Refuser
Cancel|Annuler
Skip|Passer
Close|Fermer
Back|Retour
Back to projects|Retour aux projets
Offer coins|Proposer des pièces
Send offer|Envoyer l’offre
Counteroffer|Contre-offre
Counter with a price|Proposer un autre prix
Counter with Build together|Proposer de construire ensemble
Lucky You!|Quelle chance !
Special Surprise!|Belle surprise !
Oops!|Oups !
Slow Day!|Journée tranquille !
Extra Move!|Une action de plus !
It’s All Mine!|Tout est à moi !
Oops! It’s Not Mine!|Oups ! Ce n’est plus à moi !
No actions left.|Tu n’as plus d’actions.
Roll first.|Lance le dé d’abord.
You already rolled.|Tu as déjà lancé le dé.
Finish the choice first.|Termine d’abord ton choix.
Finish the board square first.|Suis d’abord la règle de la case.
The game is finished.|La partie est terminée.
All piles are empty.|Il n’y a plus de cartes à piocher.
All projects are built.|Tous les projets sont terminés.
No trade is available.|Aucun échange possible.
That choice is no longer available.|Ce choix n’est plus disponible.
Choose one to four players.|Choisis entre un et quatre joueurs.
Choose Short Game or Full Game.|Choisis une partie courte ou complète.
Choose exactly four industries.|Choisis exactement quatre domaines.
Choose a skill another player has.|Choisis une carte dans la main d’un autre joueur.
Enter a price of at least 1 coin.|Propose au moins 1 pièce.
Enter a price between 1 and the coins you have.|Propose entre 1 pièce et le nombre de pièces que tu as.
You do not have enough coins.|Tu n’as pas assez de pièces.
You landed on Get a Skill.|Tu es sur la case « Pioche une carte ».
You chose Draw.|Tu as choisi de piocher.
Your hand is full. Return one card before seeing your new skill.|Ta main est pleine. Rends une carte avant d’en piocher une autre.
You completed a lap and earned a bonus skill.|Tu as fait un tour complet. Pioche une carte bonus.
You landed on Change Plans. Return one card to draw from a different group.|Tu es sur la case « Change de plan ». Rends une carte pour en piocher une d’un autre groupe.
Each player gets one star per card contributed.|Chaque joueur reçoit une étoile par carte apportée.
Choose a skill from another player or buy a star in a project you share.|Choisis une carte chez un autre joueur ou achète une étoile dans un projet commun.
Swap Skills · Choose a card to take. The board swap is mandatory.|Échange de cartes · Choisis une carte à prendre. Cet échange est obligatoire.
Board square|Case du plateau
Move player|Déplacer le joueur
Trigger Life Event|Déclencher un événement
Supply card|Carte de la réserve
Give skill|Donner la carte
Finished|Terminé
Create shared project|Créer un projet partagé
Advance round|Passer au tour de table suivant
Developer seed|Graine de test
Developer playtest tools|Outils de test
Developer playtest metrics|Statistiques de test
""".strip().splitlines())


def translator(language):
    return partial(translate, language)


def translate(language, message, **values):
    text = FRENCH.get(message, message) if language == 'fr' else message
    return text.format(**values) if values else text


# Saved prompts and history contain rendered English text. Match whole messages
# so player names can stay untouched while their card and project labels change.
MESSAGE_PATTERNS = """
{name} goes first.|{name} commence.
{name} takes a turn.|Au tour de {name}.
{name} passed.|{name} a passé son tour.
{name} paid {count} coins in taxes.|{name} a payé {count} pièce(s) d’impôts.
{name} paid {count} coins for repairs ({total} stars).|{name} a payé {count} pièce(s) pour les réparations ({total} étoiles).
{name}, return one skill first|{name}, rends d’abord une carte
{name} got a skill!|{name} reçoit une carte !
{name}, keep one skill|{name}, garde une carte
{name}, choose whose stars to take|{name}, choisis à qui prendre des étoiles
{name}, what will you offer?|{name}, que veux-tu proposer ?
{name}, choose a skill or star|{name}, choisis une carte ou une étoile
{name}, offer coins|{name}, propose un prix
{name}, do you accept?|{name}, acceptes-tu ?
{name}, name your price|{name}, propose ton prix
{name}, accept the new price?|{name}, acceptes-tu ce nouveau prix ?
{name}, choose a project to build together|{name}, choisis un projet à construire ensemble
{name}, build together?|{name}, veux-tu construire avec ton partenaire ?
{name}, build {item} together?|{name}, veux-tu construire « {item} » ensemble ?
{name}, choose a different split|{name}, choisis un autre partage des étoiles
{name}, accept this build counteroffer?|{name}, acceptes-tu ce nouveau partage ?
{name}, change plans?|{name}, veux-tu changer de plan ?
{name}, what are you building?|{name}, que veux-tu construire ?
{name}: {item} ({count} ★ · {percent}%)|{name} : {item} ({count} ★ · {percent} %)
Give a skill to {name}|Donner une carte à {name}
Choose a skill to give to {name}|Choisis une carte à donner à {name}
Choose how to build with {name}|Choisis comment construire avec {name}
Build with {item}|Construire avec {item}
Return {item}|Rendre {item}
one star in {item}|une étoile dans « {item} »
Buy a star in {item} from {name}|Acheter une étoile de « {item} » à {name}
Buy {item} from {name}. You have {count} coins.|Achète {item} à {name}. Tu as {count} pièce(s).
You want {item} from {name}. You landed on Swap Skills. Choose a card to give for the swap.|Tu veux {item} de {name}. Tu es sur la case « Échange de cartes ». Choisis la carte que tu vas donner.
You want {item} from {name}.|Tu veux {item} de {name}.
{name} offers {count} coins for {item}.|{name} propose {count} pièce(s) pour {item}.
{name} offered {count} coins for {item}.|{name} a proposé {count} pièce(s) pour {item}.
{name} asks for {count} coins for {item}. You have {total} coins.|{name} demande {count} pièce(s) pour {item}. Tu as {total} pièce(s).
{name} offers {item} for {other} · This offer uses one move.|{name} propose {item} contre {other} · Cette offre coûte une action.
{name} offers {item} · This offer uses one move.|{name} offre {item} · Cette offre coûte une action.
{name} declined the offer.|{name} a refusé l’offre.
{name} declined {person}’s counteroffer for {item}.|{name} a refusé la contre-offre de {person} pour « {item} ».
{name} declined to build {item} together.|{name} a refusé de construire « {item} » ensemble.
{name} paid {person} {count} coins for {item}.|{name} a payé {count} pièce(s) à {person} pour {item}.
{name} and {person} built {item} with {other}|{name} et {person} ont construit « {item} » avec {other}.
{name} and {person} built {item} together.|{name} et {person} ont construit « {item} » ensemble.
{name} built {item} with {other}|{name} a construit « {item} » avec {other}.
{name} gave {item} to {person} in exchange for {other}.|{name} a donné {item} à {person} contre {other}.
{name} gave {item} to {person}.|{name} a donné {item} à {person}.
{name} exchanged {item}.|{name} a échangé {item}.
{name} drew {item} (card {count}).|{name} a pioché {item} (carte {count}).
{name} returned {item} (card {count}) to make room.|{name} a rendu {item} (carte {count}) pour faire de la place.
{name} returned {item} (card {count}).|{name} a rendu {item} (carte {count}).
{name} lost {item} (card {count}) from {other}. {person} lost its star.|{name} a perdu {item} (carte {count}) dans « {other} ». {person} a perdu l’étoile associée.
{name} lost {item} (card {count}).|{name} a perdu {item} (carte {count}).
{name} has no free skills to lose.|{name} n’a pas de carte en main à perdre.
{name} rolled {count} and landed on {item}.|{name} a fait {count} et est sur la case « {item} ».
{name} passed START and earned a skill.|{name} a passé le départ et a gagné une carte.
Payday: {name} earned {count} coins (1 for playing + {total} for stars).|Jour de paie : {name} reçoit {count} pièce(s) (1 pour le tour + {total} pour les étoiles).
{item} is complete. {count} unused {other} skills are out of play.|« {item} » est terminé. {count} carte(s) inutilisée(s) du domaine « {other} » sont retirées.
{name} drew a Life Event Card.|{name} a pioché une carte Événement.
{name} has one action this turn.|{name} a une action pour ce tour.
{name} has {count} moves this turn.|{name} a {count} actions pour ce tour.
The Life Event “{item}” gives you a skill.|L’événement « {item} » te donne une carte.
Every {item} Owner Gets a Skill!|Les propriétaires de « {item} » piochent une carte !
Every {item} Owner Loses a Skill!|Les propriétaires de « {item} » perdent une carte !
Everyone With {item} Gets a Skill!|Les joueurs qui ont « {item} » piochent une carte !
Everyone With {item} Loses a Skill!|Les joueurs qui ont « {item} » perdent une carte !
{name} gave {count} ★ to {person}.{tail}|{name} a donné {count} ★ à {person}.{tail}
Project {count}|Projet {count}
2 different {item} skills|2 compétences différentes du domaine « {item} »
A different {item} skill|Une autre compétence du domaine « {item} »
{item} skill|Compétence du domaine « {item} »
"""


def message_pattern(line):
    source, target = line.split('|', 1)
    parts = re.split(r'\{(\w+)\}', source)
    pattern = re.escape(parts[0])
    for key, literal in zip(parts[1::2], parts[2::2]):
        expression = r'\d+' if key in ('count', 'total', 'percent') else r'.+?'
        if key == 'tail':
            expression = r'.*'
        pattern += f'(?P<{key}>{expression})' + re.escape(literal)
    return re.compile(pattern), target


PATTERNS = [message_pattern(line) for line in MESSAGE_PATTERNS.strip().splitlines()]
EXTRA = dict(line.split('|', 1) for line in """
This offer uses one move.|Cette offre coûte une action.
Your hands can only build this project with this split.|Vos cartes permettent seulement ce partage.
No coins change hands.|Aucune pièce n’est échangée.
You will contribute the requested skill.|Tu apporteras la carte demandée.
All required projects are finished!|Tous les projets demandés sont terminés !
The players ended the game early.|Les joueurs ont arrêté la partie.
No swap is available.|Aucun échange possible sur cette case.
No exchange is available.|Aucune carte ne peut être échangée.
Affected|Joueurs concernés
Drawer|Joueur qui a pioché
Give each player a name and a character.|Choisis un prénom et un personnage pour chaque joueur.
Choose exactly four Big Projects.|Choisis exactement quatre domaines.
A project needs all four matching skills before it can be built.|Il faut réunir les quatre bonnes cartes pour construire.
The skill must still be available and you need room in your hand.|La carte doit être disponible et tu dois avoir une place dans ta main.
You can buy a star only in a project you share.|Tu peux acheter une étoile seulement dans un projet partagé.
That Life Event has no eligible target.|Cet événement ne peut toucher aucun joueur pour le moment.
Unknown action.|Action inconnue.
Some skills were retired from your hand.|Certaines cartes ont été retirées de ta main.
Your previous draw included retired skills.|La pioche précédente contenait des cartes retirées du jeu.
A pending choice was closed because it included a retired skill.|Un choix a été annulé parce qu’une carte a été retirée du jeu.
Projects now use two project skills, Money Skill, and Management Skill.|Un projet utilise deux compétences du même domaine, une carte Financement et une carte Organisation.
Choose an unstarted project.|Choisis un projet qui n’a pas encore commencé.
That card is no longer in supply.|Cette carte n’est plus dans la réserve.
The active player has a full hand.|La main du joueur est pleine.
A shared project needs two players.|Un projet partagé nécessite deux joueurs.
This scenario needs the matching cards in supply.|Ce scénario nécessite les bonnes cartes dans la réserve.
Unknown developer control.|Commande de test inconnue.
lucky|Quelle chance !
surprise|Belle surprise !
oops|Oups !
slow|Journée tranquille
extra_move|Une action de plus
repair_bakery|Panne de matériel
repair_school|Réparations à l’école
repair_cars|Réparations à l’usine
repair_house|Réparation du toit
repair_clinic|Réparations à la clinique
repair_farm|Réparation du tracteur
repair_airplane|Réparation de l’avion
mine|Tout est à moi !
yours|Ce n’est plus à moi !
field_gain|Gain pour les propriétaires
field_loss|Perte pour les propriétaires
skill_gain|Gain lié à une compétence
skill_loss|Perte liée à une compétence
Turns|Tours
Minutes elapsed|Minutes écoulées
Skills drawn|Cartes piochées
Trades and gifts|Échanges et cadeaux
Big Projects completed|Projets terminés
Life Event Cards|Cartes Événement
Ineligible Life Event checks|Événements ignorés
Ownership transfers|Transferts de parts
Turns ended with no legal action|Tours sans action possible
Card locations, deck and ownership invariants checked on every save.|Les cartes et les parts sont vérifiées à chaque sauvegarde.
""".strip().splitlines())


def french_message(text):
    exact = FRENCH.get(text, EXTRA.get(text))
    if exact:
        return exact
    if re.search(r'\(\d+ ★ · \d+%\)', text):
        parts = re.split(r' · (?![^()]*\))', text)
        if len(parts) > 1:
            return ' · '.join(french_message(part) for part in parts)
    for pattern, target in PATTERNS:
        match = pattern.fullmatch(text)
        if match:
            values = match.groupdict()
            for key in ('item', 'other'):
                if key in values:
                    values[key] = french_message(values[key])
            return target.format(**values)
    for separator in (' · ', ' + ', ', '):
        if separator in text:
            return separator.join(french_message(part) for part in text.split(separator))
    if '. ' in text:
        sentences = text.split('. ')
        return ' '.join([*(french_message(part + '.') for part in sentences[:-1]),
                         french_message(sentences[-1])])
    # Card labels carry an emoji in front of the canonical skill name.
    prefix, sep, label = text.partition(' ')
    if sep and not prefix.isascii() and label in FRENCH:
        return prefix + ' ' + FRENCH[label]
    return text


def localized_message(language, text):
    return french_message(text) if language == 'fr' else text

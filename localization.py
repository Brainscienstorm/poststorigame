"""French presentation for the English rules engine and its saved messages."""
import re
from functools import partial


LANGUAGES = ('en', 'fr')

# These names are presentation only. Game fields and cards retain their original IDs.
FRENCH = dict(line.split('|', 1) for line in """
Minor Maintenance|Petit entretien
Major Maintenance|Gros entretien
Catastrophic Maintenance|Entretien d’urgence
Productivity Boost|Gain de productivité
Consumption Boom|Hausse de la consommation
Economic Boost|Coup de pouce à l’économie
Skill Expense|Dépense liée à une compétence
Skill Bonus|Prime liée à une compétence
Tax Refund|Remboursement d’impôts
City Taxes|Taxes municipales
Take One Star|Prendre une étoile
Give One Star|Donner une étoile
Project Grant|Subvention de projet
Life Event Income|Revenus d’un événement de vie
Choose the missing skill for one project.|Choisis la compétence manquante pour un projet.
Choose one star in a project you co-founded.|Choisis une étoile dans un projet que tu as cofondé.
Make room for the grant|Fais de la place pour la subvention
Return a skill you do not need for this project.|Rends une compétence dont tu n’as pas besoin pour ce projet.
Borrow 10 coins from the bank|Emprunter 10 pièces à la banque
Choose a star to pledge|Choisis une étoile à donner en garantie
The bank takes this star if you default.|Si tu ne rembourses pas le prêt, la banque prend cette étoile.
Choose a repayment plan|Choisis un plan de remboursement
Collateral|Garantie
If you default, the bank takes your entire share of this project.|Si tu ne rembourses pas le prêt, la banque prend toute ta part de ce projet.
If you default, the bank takes this star.|Si tu ne rembourses pas le prêt, la banque prend cette étoile.
Paid {paid} coins · Due now {due} · Balance {remaining}|Déjà payé : {paid} pièces · À payer maintenant : {due} · Solde : {remaining}
Ask for one more round to pay. You have {count} extensions left.|Demande un tour de table de plus pour payer. Il te reste {count} délai(s).
If you default, the bank takes {count} pledged star(s) in {project}.|Si tu ne rembourses pas le prêt, la banque prend {count} étoile(s) en garantie dans {project}.
If you default without collateral, you leave the table.|Si tu ne rembourses pas le prêt et que tu n’as aucune garantie, tu quittes la table.
Life Event bill|Facture d’un événement de vie
You owe {due} coins and have {cash}.|Tu dois {due} pièces et tu en as {cash}.
Cover the bill with a loan or a star sale. If you leave the table, the bank collects the coins you have.|Paie la facture grâce à un prêt ou à la vente d’une étoile. Si tu quittes la table, la banque prend les pièces que tu as.
Offer to sell a star|Proposer de vendre une étoile
Choose a star and a buyer|Choisis une étoile et un acheteur
Set a sale price|Fixe un prix de vente
Buy this star?|Achètes-tu cette étoile ?
Leave the table|Quitter la table
Leave the table?|Veux-tu quitter la table ?
You will still appear in the results.|Tu apparaîtras dans les résultats.
Co-owner first choice|Priorité aux copropriétaires
Loans are repaid automatically. You can ask for up to three extensions. If you default on a bank construction loan, the bank takes your entire share of that project.|Les prêts sont remboursés automatiquement. Tu peux demander jusqu’à trois délais. Si tu ne rembourses pas un prêt bancaire de construction, la banque prend toute ta part de ce projet.
{count} star(s) · Price starts at {price} coins|{count} étoile(s) · Prix de départ : {price} pièces
Nobody bought the collateral. The bank keeps it.|Personne n’a acheté la garantie. La banque la garde.
Real-World Costs|Coûts réels
Finances|Finances
A moment to celebrate what each player did well|Un moment pour célébrer le point fort de chacun
See all the ways each player did well|Voyez dans quels domaines chacun s’est distingué
Every 10 player turns, Tax Season collects coins from everyone who owes tax.|Tous les 10 tours de joueur au total, chacun paie les impôts qu’il doit.
One card shows what each player paid. The first 10 coins in your balance are tax-free.|Une seule carte montre ce que chacun a payé. Les 10 premières pièces sont exonérées.
{count} coin collected|{count} pièce prélevée
{count} coins collected|{count} pièces prélevées
Buy a share|Acheter une étoile
Buy out an owner|Racheter les parts d’un joueur
Make an offer|Faire une offre
Ask for a price|Demander un prix
Name a price|Proposer un prix
That ownership stake is no longer available.|Ces parts ne sont plus disponibles.
Buy a share to get one star. Buy out an owner to purchase all their stars in one project. You can make one deal per turn.|Achète une part pour obtenir une étoile, ou rachète toutes les étoiles d’un joueur dans un projet. Tu peux faire une transaction par tour.
Make an offer if you have a price in mind, or ask the seller what they want. Either uses your Trade action. Back lets you choose a different trade.|Fais une offre si tu as un prix en tête, ou demande le prix au vendeur. Les deux utilisent ton action Échanger. Retour permet de choisir un autre échange.
Name a price to sell your entire stake in this project, or decline to keep it.|Propose un prix pour toutes tes parts de ce projet ou refuse pour les garder.
Accept the seller’s price, decline, or make one counteroffer. The seller then accepts or declines.|Accepte le prix, refuse ou fais une seule contre-offre. Le vendeur accepte ou refuse ensuite.
Review the ownership and income. Accept the offer, decline, or name one different price.|Vérifie les parts et les revenus. Accepte, refuse ou propose un autre prix.
Enter the total price in whole coins. Check the project statement, then send your price or go back.|Saisis le prix total en pièces entières. Consulte le bilan, puis envoie ton prix ou reviens en arrière.
Check the price and the statement. Accept to exchange the coins and ownership, or decline to keep things as they are.|Vérifie le prix et le bilan. Accepte pour échanger les pièces et les parts ou refuse pour les garder.
Enter the amount, loan price, and repayment rounds. Review the payment schedule before sending.|Saisis le montant, le coût et le nombre de tours. Vérifie l’échéancier avant d’envoyer.
Check the amount borrowed, total to repay, and payments before you decide.|Vérifie le montant emprunté, le total à rembourser et les paiements avant de décider.
I like a good deal that leaves me with coins to spare.|J’aime les bonnes affaires qui me laissent des pièces en réserve.
I look for the skill I’m missing so I can build and earn stars.|Je cherche la compétence qui me manque pour construire et gagner des étoiles.
If I like your offer, I might still ask if you can make it a little better.|Même si ton offre me plaît, je pourrais te demander un peu mieux.
I look for trades that help me build my next project and grow what I own.|Je cherche des échanges pour construire mon prochain projet et gagner des parts.
I’ll spend on a good deal, but I keep some coins ready for my next move.|Je dépense pour une bonne affaire et je garde des pièces pour mon prochain coup.
I look at what we can each build after a trade and use that to bargain.|Je regarde ce que chacun peut construire après un échange pour mieux négocier.
I figure out how much you need what I have before I name my price.|Je regarde à quel point tu as besoin de ce que j’ai avant de fixer mon prix.
I watch what’s coming due and decide when it pays to spend or keep my coins.|Je surveille les paiements à venir pour décider quand dépenser ou garder mes pièces.
I look at what everyone owns and what could go wrong before I buy or build.|Je regarde les parts de chacun et les risques avant d’acheter ou de construire.
Owner|Propriétaire
Total cost|Coût total
Total gains|Gains totaux
Net return so far|Gain net à ce jour
Transaction history|Historique des opérations
Previous owners|Propriétaires précédents
Opening ownership|Début du suivi
Construction|Construction
Star purchase|Achat d’une étoile
Life Event transfer|Transfert après un événement de vie
Loan settlement|Règlement d’un prêt
Bank auction|Enchères de la banque
Building cost|Coût de construction
Purchase cost|Prix d’achat
Share of loan fee|Part du coût du prêt
Repairs|Réparations
Star income|Revenus de l’étoile
Sale proceeds|Produit de la vente
View this star|Voir cette étoile
View project statement|Voir le bilan du projet
This statement starts when tracking became available.|Ce bilan commence à la mise en place du suivi.
That star is no longer available.|Cette étoile n’est plus disponible.
Round {number}|Tour de table {number}
+{amount} coins per round|+{amount} pièce(s) par tour de table
{name}’s current finances|Finances de {name}
Coins on hand|Pièces en main
Owed to the bank|Dettes envers la banque
Owed to players|Dettes envers les joueurs
Lent to players|Prêts accordés aux joueurs
{amount} coins remaining|{amount} pièce(s) restantes
Amount {amount} + loan price {fee} = {total} coins|Montant {amount} + coût du prêt {fee} = {total} pièce(s)
Original amount · {amount} coins|Montant initial · {amount} pièce(s)
{rounds} repayment rounds left|{rounds} tour(s) de remboursement restant(s)
{rounds} repayment rounds|{rounds} tour(s) de remboursement
{count} payment of {amount} coins|{count} paiement de {amount} pièce(s)
{count} payments of {amount} coins|{count} paiements de {amount} pièce(s)
Repayment rounds|Tours de remboursement
Money borrowed|Montant emprunté
Loan price|Coût du prêt
Send counteroffer|Envoyer la contre-offre
Enter all three loan terms.|Renseigne les trois conditions du prêt.
Enter an available whole-coin amount, a price of at least 1, and a round for each payment.|Saisis un montant entier disponible, un coût d’au moins 1 pièce et un nombre de tours qui permet de payer au moins 1 pièce par tour.
Settle missed payment|Régler le paiement manqué
Left the table|A quitté la table
Best Risk Taker|Meilleure prise de risque
Projects financed and repaid|Projets financés et remboursés
a player loan|un prêt entre joueurs
Loans are repaid automatically. If you miss a payment, you can ask for up to three extensions. A lender can take a star if you cannot repay. Without a star, you leave the table and still qualify for trophies.|Les remboursements sont automatiques. En cas de paiement manqué, tu peux demander jusqu’à trois délais. Si tu ne rembourses pas, le prêteur peut prendre une étoile. Sans étoile, tu quittes la table et tu peux toujours gagner des trophées.
This option uses Competitive results and adds two Life Event spaces.|Cette option utilise les résultats compétitifs et ajoute deux cases Événement de vie.
A solo build costs 10 coins. A shared build costs 2 coins per star. If you cannot repay a loan, you may lose a project star or leave the table.|Construire seul coûte 10 pièces. À plusieurs, chaque étoile coûte 2 pièces. Si tu ne rembourses pas un prêt, tu risques de perdre une étoile ou de quitter la table.
About Real-World Costs|À propos des coûts réels
Build on your own for 10 coins or split 8 coins with a partner. If you are short, borrow from the bank or make a deal with another player.|Construis seul pour 10 pièces ou partage 8 pièces avec un partenaire. S’il te manque des pièces, emprunte à la banque ou négocie avec un autre joueur.
Loans come out of your coins each round. If you cannot pay, you may lose the star you pledged. The bank auctions stars it takes. There are two extra Life Event spaces.|Tu rembourses automatiquement chaque tour de table. Si tu ne peux pas payer, tu risques de perdre l’étoile donnée en garantie. La banque revend ses étoiles aux enchères. Il y a deux cases Événement de vie de plus.
Bank|Banque
Bank loan|Prêt bancaire
Review loan|Vérifier le prêt
Accept loan|Accepter le prêt
Send loan request|Envoyer la demande de prêt
Pay with coins|Payer avec mes pièces
Cancel build|Annuler la construction
Payment notice|Avis de paiement
Give up the pledged star|Céder l’étoile donnée en garantie
Ask for an extension|Demander un délai
Bank extension|Délai accordé par la banque
1 more round, 1 extra coin|1 tour de table de plus, 1 pièce supplémentaire
Ask for 1 extra coin|Demander 1 pièce supplémentaire
Ask for 2 extra coins|Demander 2 pièces supplémentaires
Decline and take the star|Refuser et prendre l’étoile
Place bid|Enchérir
No bids yet|Aucune enchère
Net coins at the end|Pièces après prise en compte des prêts
Construction costs apply.|Les coûts de construction s’appliquent.
A pledged star cannot be sold.|Une étoile donnée en garantie ne peut pas être vendue.
Bid more than the current bid and only what you can pay.|Enchéris au-dessus de l’offre actuelle et dans la limite de tes pièces.
You do not have enough coins.|Tu n’as pas assez de pièces.
{borrower} owes {lender} {amount} coins|{borrower} doit {amount} pièce(s) à {lender}
{amount} coins per round|{amount} pièce(s) par tour de table
Next payment in round {round}|Prochain paiement au tour de table {round}
Skip the next payday before repayments start.|Aucun remboursement au prochain jour de paie. Les remboursements commencent au jour de paie suivant.
A solo build costs 10 coins. A shared build costs 2 coins per star. If you are short, you can borrow. A loan puts one of your new stars at risk.|Construire seul coûte 10 pièces. À plusieurs, chaque étoile coûte 2 pièces. Tu peux emprunter s’il te manque des pièces. Un prêt met une de tes nouvelles étoiles en jeu.
One more round|Un tour de table de plus
Each round, earn one coin for playing and one per star you own. Each Money or Management Skill earns one extra coin, in your hand or in a project.|Chaque tour de table, gagne une pièce pour avoir joué et une par étoile. Chaque carte Financement ou Organisation rapporte une pièce de plus, en main ou dans un projet.
{name} earned {amount} coins · 1 for playing + {stars} for stars + {general} for general skills|{name} reçoit {amount} pièce(s) · 1 pour le tour + {stars} pour les étoiles + {general} pour les compétences générales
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
Ownership|Parts
{name}’s ownership|Parts de {name}
No project stars yet.|Aucune étoile dans un projet pour le moment.
Open project|Projet à construire
Locked project|Projet verrouillé
Build the previous project in this industry to unlock this one.|Construis le projet précédent dans ce domaine pour débloquer celui-ci.
{count} star|{count} étoile
{count} stars|{count} étoiles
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
Highest Net Worth|Patrimoine net le plus élevé
Net worth|Patrimoine net
{cash} cash + {stars} in stars + {receivable} owed to you − {owed} you owe|{cash} pièces + {stars} en étoiles + {receivable} à recevoir − {owed} à rembourser
Star value is estimated at {count} rounds of star income.|La valeur des étoiles est estimée à {count} tours de revenus.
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
{name}, bid on the collateral|{name}, veux-tu enchérir sur la garantie ?
Buy for {count} coins|Acheter pour {count} pièces
Bank took {count} ★ in {item}. The loan is closed.|La banque a pris {count} ★ dans {item}. Le prêt est clos.
{name} gave one star to {other} in {item}.|{name} a donné une étoile à {other} dans {item}.
{name}, buy out an owner?|{name}, veux-tu racheter les parts d’un joueur ?
{name}, name a price?|{name}, veux-tu proposer un prix ?
{count} stars in {item}|{count} étoile(s) dans {item}
{item} star in {other}|étoile {item} dans {other}
Buy {item} from {name}|Acheter {item} à {name}
{name} leaves the table.|{name} quitte la table.
{name}, set the loan terms|{name}, fixe les conditions du prêt
{name} would borrow from {other}.|{name} emprunterait à {other}.
Extensions used: {count} of 3|Délais utilisés : {count} sur 3
{name} is asking for one more round.|{name} demande un tour de table de plus.
{name}, choose a project to take one star|{name}, choisis un projet dans lequel prendre une étoile
{payer} paid {count} coins to {other} for {item}.|{payer} a payé {count} pièce(s) à {other} pour {item}.
construction loan for {item}|le prêt de construction de {item}
building {item}|la construction de {item}
loan on {item}|le prêt pour {item}
a star in {item}|une étoile dans {item}
{name}, pay {count} coins to build|{name}, paie {count} pièce(s) pour construire
You have {count} coins. A loan pledges your {item} star.|Tu as {count} pièce(s). Un prêt met ton étoile {item} en garantie.
Ask {name} for a loan|Demander un prêt à {name}
{count} coins per round for {total} rounds ({amount} total)|{count} pièce(s) par tour de table pendant {total} tours ({amount} au total)
{name}, choose loan terms|{name}, choisis les conditions du prêt
{name} would borrow {count} coins from {other}.|{name} emprunterait {count} pièce(s) à {other}.
{count} coins borrowed|{count} pièce(s) empruntée(s)
{name}, accept these loan terms?|{name}, acceptes-tu ces conditions ?
{name}, you owe {count} coins|{name}, tu dois {count} pièce(s)
Pledged star: {item}.|Étoile donnée en garantie : {item}.
{count} coins left before the extension.|Il reste {count} pièce(s) à rembourser avant le délai.
{name}, give one more round?|{name}, donner un tour de table de plus ?
{name} is asking for more time on {item}.|{name} demande plus de temps pour {item}.
{name}, accept the extension?|{name}, acceptes-tu ce délai ?
{count} extra coins.|{count} pièce(s) supplémentaire(s).
{name} got one more round to pay. {count} coins left on the loan.|{name} a un tour de table de plus. Il reste {count} pièce(s) à rembourser.
{other} took {name}’s star in {item}. The loan is closed.|{other} a pris l’étoile de {name} dans {item}. Le prêt est clos.
{name}, bid for a bank star|{name}, enchéris pour une étoile de la banque
Highest bid: {count} coins|Meilleure enchère : {count} pièce(s)
Payday: {name} earned {count} coins (1 for playing + {total} for stars + {amount} for general skills).|Jour de paie : {name} reçoit {count} pièce(s) (1 pour le tour + {total} pour les étoiles + {amount} pour les compétences générales).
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
            if values.get('payer') == 'Bank':
                values['payer'] = FRENCH['Bank']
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

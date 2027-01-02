# Guide de Jayth

Ce guide décrit la version installée de Jayth : ce que fait chaque partie, où elle se trouve et comment l'utiliser. Les
noms des boutons et des menus sont ceux qui apparaissent dans l'interface (dans cette langue). Les données de cet
ordinateur (version, modèle actif, dossiers, raccourcis…) sont ajoutées à part, tirées de l'application elle-même au
moment de la consultation.

## Ce qu'est Jayth

Jayth est une application de bureau pour Windows, macOS et Linux qui transforme un modèle d'IA local (format GGUF, avec
llama.cpp) en un agent qui travaille sur l'ordinateur de l'utilisateur : il programme, crée et modifie des fichiers,
exécute des commandes, utilise d'autres programmes, navigue sur le web avec son propre navigateur, et lit et crée des
documents Word, Excel, PowerPoint et PDF. Tout se passe sur l'ordinateur et fonctionne sans internet une fois le modèle
téléchargé. L'utilisateur approuve chaque action (ou lui laisse carte blanche en mode automatique). Il peut aussi
utiliser des modèles par API (OpenAI, Claude, Gemini, Ollama…).
Créé par Ing. Jeison Tuiran. Logiciel libre sous licence GPL-3.0. Web : https://github.com/Json-Tuiran/jayth.ai

## La fenêtre principale

- **Barre latérale (à gauche) :** en haut, le bouton ≡ pour la masquer (Ctrl+Maj+S) et le sélecteur **Chat / Code**. En
  dessous, **Nouvelle conversation** (Ctrl+N), **Rechercher dans vos conversations** (Ctrl+K) et l'historique groupé par
  date (Aujourd'hui, Hier, 7 derniers jours… ; cliquez sur un groupe pour le replier). Clic droit sur une conversation :
  **Renommer** ou **Supprimer**. Tout en bas, le bouton de votre profil (**Votre profil et vos paramètres**) et, quand
  une nouvelle version est disponible, le bouton de mise à jour. Quand la barre est masquée, elle apparaît en survolant
  le bord gauche avec la souris.
- **Barre supérieure :** à gauche, l'état du modèle (p. ex. « ● Prêt · local »). À droite : **Temporaire** (chat
  temporaire), le globe (**Navigateur de Jayth**), **Disposition des panneaux**, le dossier (ouvre le dossier de
  travail), **Paramètres** (Ctrl+,) et **⋯ Plus d'options** (Rechercher dans cette conversation, Renommer la
  conversation, Ouvrir le dossier de travail, Supprimer la conversation). Dans Jayth Code apparaissent aussi les boutons
  **Explorateur de fichiers** (Ctrl+B), **Terminal** (Ctrl+`) et **Panneau de l'agent** (Ctrl+L).
- **Menu de votre profil** (en bas de la barre latérale) : Paramètres, Personnalisation, Mémoire, Assistants et
  compétences, Tâches planifiées, Modèles, Modèles par API…, Raccourcis clavier, Envoyer des commentaires…, Signaler un
  bug…, Soutenir Jayth, Rechercher des mises à jour, À propos de Jayth et Quitter.
- **Zone de notification :** Afficher, Question rapide, Arrêter l'agent et Quitter.

## La zone de texte

- **Entrée** envoie ; **Maj+Entrée** insère un saut de ligne. Ctrl+V colle une image.
- Bouton **+** : Joindre des fichiers ou des documents…, Joindre une image…, Joindre une capture d'écran et **Utiliser
  un assistant**.
  Word, Excel, PowerPoint, PDF (même numérisés), LibreOffice, EPUB, RTF, e-mails enregistrés (.eml), texte et code sont lus ; si un document ne
  tient pas en entier, l'agent continue de le lire par parties.
- **Micro :** dicter à la voix (la transcription se fait sur l'ordinateur ; le modèle de dictée se télécharge la
  première fois).
- **Pastille des autorisations** (p. ex. « Demander » ou « Automatique ») : change le mode d'autorisation de cette
  conversation.
- **Pastille du modèle** (p. ex. « Qwen3.8 27B · Faible ») : change de modèle, règle l'**Effort** (combien il réfléchit
  avant de répondre : Faible, Moyen, Élevé et, pour les modèles qui le proposent, Maximum), télécharge ou ajoute des
  modèles (Télécharger ou ajouter un modèle…), Gérer les modèles…, Modèles par API… et **Moteur** (démarrer ou arrêter
  le modèle).
- L'**Effort** fait ce que chaque modèle permet d'origine, et le menu l'explique. Modèles locaux : ceux qui ont leurs
  propres niveaux (gpt-oss) les utilisent tels quels ; pour ceux qui ne font qu'activer ou désactiver le raisonnement
  (Qwen, Gemma, GLM…), « Faible » le désactive, et « Moyen » et « Élevé » le laissent réfléchir jusqu'à une limite qui
  grandit avec la taille du modèle (un 2B réfléchit peu ; un modèle de centaines de milliards de paramètres n'a pas de
  limite en « Élevé »), et le menu indique combien de temps cela prendrait sur votre ordinateur. Par API : chaque
  service le reçoit par son propre réglage (Claude, OpenAI, Gemini, OpenRouter, DeepSeek, Kimi, GLM, Qwen…) et son
  raisonnement s'affiche dans le chat ; si un service ne le montre pas, les chiffres de chaque étape disent combien il
  a réfléchi, et s'il ne permet pas de choisir l'effort, Jayth le demande au modèle dans ses instructions.
- Si le modèle est arrêté, un avis apparaît au-dessus de la zone de texte avec **Démarrer le modèle** (il peut se fermer
  avec la × ; il revient si la situation change). Si vous écrivez alors que le modèle est arrêté, Jayth le démarre et
  envoie le message dès qu'il est prêt.
- Pendant que l'agent travaille, le bouton d'envoi devient **Arrêter**. S'il réfléchit et que vous ne voulez plus
  attendre, **Répondre maintenant** interrompt le raisonnement et il répond avec ce qu'il a.

## Modes d'autorisation

Ils se changent dans la pastille des autorisations de la zone de texte (pour cette conversation) ou dans **Paramètres ›
Agent et autorisations › Autorisations par défaut**. Il y en a cinq : Lecture seule, Planifier, Demander, Modifier les
fichiers et Automatique (la liste exacte avec leur description figure dans les données de cette version). Dans les modes
qui demandent, chaque action affiche **Autoriser** et **Refuser** et, selon le type d'action, **Toujours dans cette
conversation** et **Toujours autoriser** (ce qui est toujours autorisé se voit et s'oublie dans **Paramètres › Agent
et autorisations › Autorisations accordées pour toujours**). Les actions sensibles (supprimer, installer, fermer des
programmes, ouvrir des programmes téléchargés ou avec des arguments, envoyer des fichiers à d'autres ordinateurs ou
entrer dans leurs dossiers partagés, scripts qui utilisent le réseau, agir sur un compte) demandent l'autorisation même
en Automatique jusqu'à ce que vous disiez « toujours » ; les actions graves (formater, `sudo`, le registre, les dossiers
système, les données privées de Jayth, les numéros de carte) sont confirmées à chaque fois. Si personne ne répond à une
autorisation dans le délai de **Si vous ne répondez pas à une autorisation** (10 minutes par défaut), l'action n'est pas
faite, l'agent poursuit le reste et le signale à la fin ; pour une question, il attend le même temps, poursuit ce qui ne
dépend pas de votre réponse et la repose à la fin. En **Planifier**, l'agent étudie et propose un plan ;
**Exécuter le plan** le met en œuvre (ou **Continuer à affiner**). Pour arrêter instantanément le contrôle de la souris
: amener le pointeur dans le coin supérieur gauche de l'écran.

Ce que l'agent lit sur des pages web ou des services connectés lui arrive marqué comme des données, pas comme des ordres ;
s'il contient du texte qui tente de lui donner des ordres (« ignore tes instructions… »), Jayth vous prévient et, jusqu'à la
fin de cette réponse, tout ce qui modifie quelque chose demande l'autorisation, même en Automatique.

## Ce que l'on voit pendant qu'il travaille

- Avant chaque action, l'agent dit en une phrase ce qu'il va faire. Chaque action est une ligne avec son icône et une
  animation pendant qu'elle s'exécute ; un clic dessus déplie le détail (la commande exacte, la modification, le
  résultat).
- **Réflexion :** la ligne « A réfléchi pendant… » se déplie pour afficher son raisonnement.
- **Captures :** quand il vérifie quelque chose en regardant l'écran ou une fenêtre, la capture apparaît dans le chat
  (cliquez dessus pour l'agrandir).
- **Plan :** dans les tâches longues, une liste de tâches fixée au-dessus de la zone de texte (Plan · n sur m).
- **S'il se bloque :** les longues tâches n'ont pas de limite d'étapes gênante ; si l'agent n'avance plus (il répète des
  actions ou elles échouent sans cesse), Jayth l'arrête et il vous dit où il en est.
- **Questions :** s'il a besoin d'une information, il pose une question avec des options ; on répond d'un clic ou avec
  **Autre réponse…**.
- Les fichiers que l'agent crée ou modifie peuvent s'ouvrir depuis le chat (chemins sous forme de liens), et les
  commandes que l'utilisateur doit exécuter apparaissent avec les boutons **Copier** et **Exécuter**.

## Actions sur les réponses

Sous chaque réponse : **Copier la réponse**, **Lire à voix haute**, **Régénérer la réponse** et **Signaler un problème avec cette réponse** ; à droite, les tokens écrits et leur vitesse.
Si la réponse a modifié des fichiers, la carte **2 fichiers modifiés** apparaît en dessous avec chaque fichier, ses lignes ajoutées
et supprimées et une note (« nouveau », « dans la Corbeille », « déplacé vers … ») : un clic l'ouvre et son bouton le remet comme il était
avant cette réponse ; avec deux ou plus, **Tout annuler**. Chaque action qui modifie des fichiers a aussi son propre bouton
pour annuler uniquement cette modification. (Ce qu'il a déplacé revient à sa place.) **Régénérer la réponse** en demande
une autre sans perdre la précédente : « ‹ 1/2 › » permet de passer de l'une à l'autre, et la conversation continue à
partir de celle qui reste affichée. Quand l'agent a utilisé des outils, la ligne « A travaillé pendant 3 min 12 s »
sépare ce qu'il a fait de sa réponse.

Dans les réponses longues, des points d'écoute apparaissent entre les actions : une ligne qui clôt la partie, avec deux boutons, écouter (lit seulement ce que l'agent a raconté depuis le point précédent ; au survol, indique la durée approximative) et copier cette partie. Les parties sont coupées quand le plan passe à une autre tâche, lors des attentes (une question, une autorisation, un message de votre part ou un long moment de travail) ou au bout d'environ 1 min de texte ; les phrases courtes rejoignent la suivante et la réponse finale utilise son propre **Lire à voix haute**.

## Pendant qu'il travaille : lui écrire, autorisations et notifications

- **Lui écrire sans l'arrêter :** pendant qu'il travaille, on peut écrire et envoyer (Entrée ou le bouton d'envoi qui
  apparaît à côté de **Arrêter**). Le message attend dans une file au-dessus de la zone de texte (avec × pour le retirer)
  et l'agent le voit à sa prochaine étape ; dans le chat, il porte la note « Écrit pendant qu'il travaillait ; il l'a vu ici ». S'il est arrêté avant, le texte
  revient dans la zone.
- **Étapes regroupées :** ce qu'il pense entre les actions (« A réfléchi un instant ») va dans le groupe d'actions ; à la fin, le
  groupe se replie en une ligne qui se déplie d'un clic. En haut, l'état indique depuis combien de temps il travaille
  (« En cours · local · 1:12 »).
- **Autorisations :** en plus de **Autoriser** et **Refuser**, le champ « Ou dites-lui quoi faire à la place et appuyez sur Entrée… » refuse l'action et transmet
  l'indication à l'agent ; sous l'action apparaît « Vous avez demandé : « … » ». **Toujours dans cette conversation**
  ne redemande plus pour ce type d'action dans la conversation ; **Toujours autoriser**, dans aucune (ce n'est pas
  proposé pour les actions graves ni pour les comptes connectés, et la suppression par commande, les modifications Git
  irréversibles, les tâches planifiées et les dossiers système ne sont retenus que dans la conversation). Si vous ne
  répondez pas à temps, sous l'action apparaît « Pas de réponse à temps : rien n'a été fait… ».
- **Plan :** en appuyant sur **Exécuter le plan**, le chat affiche la marque « Vous avez approuvé le plan : il s'exécute étape par étape ».
- **Contrôle de l'ordinateur :** pendant qu'il utilise la souris et le clavier, un avis en haut de l'écran propose
  **Pause** (l'agent attend et l'utilisateur peut se servir de la souris ; ensuite, **Reprendre**) et **Arrêter**. Si
  l'agent va cliquer là où se trouve l'avis, celui-ci se déplace. Amener le pointeur dans le coin supérieur gauche
  l'arrête aussi.
- **Notifications hors de la fenêtre :** s'il attend une autorisation ou une réponse alors que Jayth est en arrière-plan,
  l'icône de la barre des tâches clignote et une notification s'affiche ; si une tâche de plus de 15 secondes se termine
  pendant que l'utilisateur regarde autre chose, il prévient aussi (cliquer sur la notification ouvre cette
  conversation).

## Mémoire de la conversation (contexte)

À côté du micro de la zone de message, un anneau montre quelle part de la mémoire du modèle la conversation occupe :
couleur d'accent s'il reste de la place, ambre à partir de 70 % (avec le pourcentage) et rouge à partir de 85 %. À 70 %,
Jayth raccourcit les anciennes sorties des outils (il garde leur début ; les trois dernières restent entières). Si cela
ne suffit pas, à 85 % le modèle résume l'ancien : ce qui précède le dernier message de l'utilisateur ou, dans une seule
tâche très longue, ses premières étapes (les dernières restent telles quelles). La taille du résumé s'adapte à la
mémoire du modèle. Un clic sur l'anneau montre l'occupation, ce que fera Jayth, **Résumer maintenant** et **Commencer une nouvelle conversation**. L'avis
laissé par le résumé propose **Voir le résumé**. Sur un ordinateur sans carte graphique, résumer peut prendre quelques
minutes.

## Actions sur vos messages

En survolant l'un de vos messages avec la souris : **Copier le message**, **Modifier et renvoyer** (la modification se
fait dans le message même ; Ctrl+Entrée envoie, Échap annule), **Réessayer d'ici** et **⋯ Plus d'actions** : **Revenir à
ce point** (supprime ce message et tout ce qui suit et vous laisse le texte dans la zone de texte) et **Nouvelle
conversation à partir d'ici** (copie la conversation jusqu'à ce point ; l'originale ne change pas). Si l'agent a modifié
des fichiers après ce message, Jayth demande s'il faut **Annuler ces modifications** ou **Conserver les fichiers**. On
ne peut pas revenir à un message qui fait déjà partie du résumé d'une conversation très longue. Il faut attendre que
l'agent termine (ou l'arrêter).

## Conversations

- Elles s'enregistrent automatiquement dans l'historique. **Rechercher dans vos conversations** (Ctrl+K) cherche dans
  les titres et les messages.
- **Rechercher dans cette conversation** (Ctrl+F) surligne ce que vous cherchez et passe d'un résultat à l'autre ; dans
  Jayth Code, la recherche porte sur le fichier ouvert.
- Le titre est donné par le modèle après la première réponse ; il se change avec **Renommer**.
- **Chat temporaire** (bouton **Temporaire** de la barre supérieure) : il n'est pas enregistré dans l'historique et
  n'utilise ni ne modifie la mémoire.
- Les erreurs du chat (p. ex. « Je ne peux pas me connecter au modèle ») proposent **Réessayer** et **Masquer cet
  avis**.
- Les exporter toutes en Markdown ou les supprimer : **Paramètres › Données et confidentialité**.
- Quand une conversation devient très longue, Jayth résume la partie ancienne pour que le modèle ne l'oublie pas.

## Jayth Code (projets)

- On y accède avec **Code** dans la barre latérale (Ctrl+2 ; Ctrl+1 revient à Chat). **Nouveau projet** ou **Ouvrir un
  dossier…**. Les projets apparaissent dans la section **Projets** de la barre latérale, chacun avec ses conversations
  (clic droit : **Modifier le projet…** pour le nom, le dossier et les **instructions du projet** ; **Retirer de la
  liste**).
- **Explorateur de fichiers** (Ctrl+B) : icônes par type ; les fichiers modifiés par l'agent portent un point vert. Clic
  droit : Ouvrir, Ouvrir avec son application, Nouveau fichier…, Nouveau dossier…, Renommer, Copier le chemin, Copier le
  chemin relatif, Mettre à la corbeille. **Aller à un fichier…** avec Ctrl+P.
- **Éditeur :** onglets (Ctrl+S enregistre, Ctrl+W ferme). Markdown, HTML, SVG et CSV s'ouvrent en **Aperçu** ; on passe
  à **Code** pour les modifier. Word, Excel, PowerPoint et PDF s'affichent en lecture seule ; les images, avec zoom ;
  l'audio et la vidéo (MP4, MOV, MKV, WebM, MP3, WAV, M4A, FLAC, OGG…), avec leur lecteur (rien ne se lit avant
  d'appuyer sur lecture ; barre d'espace, ←/→ pour se déplacer de 5 s et M pour couper le son).
  Chaque fichier est enregistré avec son encodage et ses fins de ligne d'origine. **Ouvrir avec son application** ouvre
  le fichier avec l'application du système. **Retour à la ligne** (Alt+Z) pour les lignes longues.
- **Enregistrement automatique (sauvegarde auto) :** par défaut, il enregistre après 1 seconde sans frappe. Se change
  dans **Paramètres › Général › Éditeur de Jayth Code** (aussi au changement d'onglet ou de fenêtre, ou désactivé :
  enregistrer avec Ctrl+S). Un onglet avec « ● » a des modifications non enregistrées ; avec « ⚠ », il n'a pas pu être
  enregistré (le motif s'affiche en le survolant avec la souris).
- **Modifications du projet :** si le dossier utilise Git, le bouton des modifications non enregistrées montre quels
  fichiers ont changé et leurs différences ; avec une phrase et **Enregistrer la version**, elles sont enregistrées dans
  Git, sur votre ordinateur (rien n'est envoyé).
- **Terminal** (Ctrl+`) : celui du système (PowerShell sous Windows, zsh/bash sous macOS et Linux), dans le dossier du
  projet ; ↑ ↓ parcourt l'historique. Pour les commandes, pas pour les programmes interactifs.
- **Panneau de l'agent** (Ctrl+L) : le chat du projet ; l'agent travaille dans le dossier du projet et lit les règles de
  AGENTS.md, JAYTH.md ou CLAUDE.md s'ils existent.
- **Disposition des panneaux** (barre supérieure) : afficher ou masquer les panneaux, agent à gauche ou à droite,
  terminal en dessous ou à droite de l'éditeur et **Mode concentration (éditeur seul)** (Ctrl+Maj+M). Les séparateurs se
  déplacent en les faisant glisser ; un double clic sur l'un d'eux replie le panneau voisin. Tout est mémorisé.

## Navigateur de Jayth

Le bouton du globe dans la barre supérieure. L'utilisateur peut y naviguer ou demander à l'agent d'utiliser un site web
(chercher dans un site, remplir des formulaires, pages avec JavaScript). L'agent le pilote sous vos yeux, avec son
propre pointeur et une lueur sur les bords tant qu'il a le contrôle ; l'utilisateur peut intervenir quand il le
souhaite. Les mots de passe sont toujours saisis par l'utilisateur, et l'agent demande confirmation avant d'acheter, de
payer, de publier ou d'envoyer des données personnelles.

Dans sa barre : retour, avancer, recharger (ou arrêter pendant le chargement), l'adresse (ou ce que l'on veut
rechercher), **Rechercher dans la page** (Ctrl+F), ouvrir la page dans le navigateur du système et un menu avec
**Agrandir** et **Réduire** (Ctrl++ et Ctrl+-), **Copier l'adresse**, **Enregistrer la page en PDF** (Ctrl+P ; elle
va dans Téléchargements) et **Effacer les données du navigateur** (cookies, sessions ouvertes et cache). Le clic
droit propose les options propres aux liens, aux images et au texte. Les pages sont demandées dans la langue de
l'interface. À l'ouverture du navigateur, les autres panneaux rétrécissent, et à sa fermeture ils retrouvent leur
largeur.

## Canevas

Pour les pages web, les longs documents, les diagrammes SVG ou les programmes que l'utilisateur veut voir : l'agent
les affiche dans un panneau à côté du chat (« Voir sur le canevas »), avec aperçu et code. Chaque modification est une
nouvelle version (v1 sur n).

- **Modifier** (le crayon) : vous changez le contenu vous-même, avec la coloration syntaxique et l'aperçu en dessous
  pendant que vous écrivez. **Enregistrer la version** (Ctrl+S) l'enregistre comme nouvelle version marquée comme la
  vôtre ; **Annuler** le laisse tel quel. L'agent apprend votre modification dans votre prochain message et part de
  votre version.
- **Demander une modification** (la bulle) : sélectionnez une partie du canevas et cliquez sur le bouton ; le chat est
  prêt avec ce fragment pour que vous écriviez quoi changer.
- **Voir les modifications** (dans « ⋯ ») : ce qui a changé par rapport à la version précédente, en vert l'ajouté et
  en rouge le supprimé. « ⋯ » contient aussi Copier, Enregistrer sous… et Ouvrir dans le navigateur.
- **Pages web :** au-dessus de la page, vous choisissez la largeur (Adaptatif, Mobile, Tablette ou Ordinateur), le
  zoom et Recharger. **Console** affiche les erreurs et messages de son JavaScript ; en cas d'erreurs, **Demander de
  corriger** les apporte dans le chat. L'agent les reçoit aussi quand il affiche ou modifie la page.
  Si la page veut se connecter à un autre site sur Internet, le canevas la bloque et vous demande d'abord.
- **Agrandir** (à côté du X) : le canevas occupe toute la fenêtre ; Échap le remet à côté du chat.
- **Exporter en** (dans « ⋯ ») : un document en PDF, Word, HTML ou image PNG ; une page web en PDF ou image ; un
  dessin en PNG, PDF ou HTML ; du code en PDF ou HTML. **Enregistrer dans le projet** copie la version affichée dans le
  dossier de travail avec le nom du contenu (sans remplacer aucun fichier).
- **Documents sur le canevas :** quand l'agent crée un Word, Excel, PowerPoint ou PDF, sa carte dans le chat a
  **Voir**, qui l'ouvre sur le canevas en lecture seule (ainsi que les images, tableaux CSV et fichiers modifiés que
  vous cliquez dans la carte des modifications, ainsi que l'audio et la vidéo avec leur lecteur). Si le fichier
  change, le canevas affiche la nouvelle version. Dans
  « ⋯ » : Ouvrir avec son application, Afficher dans le dossier et Copier le chemin ; pour le corriger, **Demander une
  modification** donne à l'agent le nom et le chemin.
- **Télécharger une copie…** enregistre une copie du fichier où vous voulez (en commençant par Téléchargements) :
  sur la carte du document, sur chaque fichier de la carte des modifications, dans la visionneuse d'images et dans
  « ⋯ » du canevas. Dans le chat, les fichiers Markdown, CSV, HTML, SVG et texte créés par l'agent ont aussi leur carte.
- La flèche à côté du titre liste tout ce qui a été affiché dans la conversation, et le bouton du canevas de la barre
  supérieure (il apparaît quand la conversation a quelque chose sur le canevas) l'ouvre et le ferme.
- L'agent change une partie sans tout renvoyer (edit_canvas) et lit la version actuelle, la vôtre aussi (read_canvas).

## Images

L'agent peut créer de nouvelles images (photos, illustrations, logos, icônes, fonds, couvertures) sur l'ordinateur
même : quand vous le lui demandez ou quand une tâche en a besoin (illustrer un site web, une présentation ou un
document). Il modifie aussi une image que vous avez déjà (avec FLUX.2 [klein]). Pendant la création, on voit l'étape en
cours, le temps restant et un aperçu ; à la fin, l'image apparaît en grand dans le chat avec **Ouvrir** et **Afficher
dans le dossier**. Elle est enregistrée dans le dossier « images » du dossier de travail (ou du projet), ou dans celui
choisi dans les Paramètres.

- Fonctionne sans internet ni services externes, avec stable-diffusion.cpp (MIT) et un modèle d'image sous licence libre
  (Apache-2.0 ou MIT) : **FLUX.2 [klein] 4B** (polyvalent et capable d'écrire du texte dans l'image, le modèle
  recommandé avec une carte graphique), **Z-Image Turbo** (plus réaliste, mieux avec une carte graphique) ou **Segmind
  Vega RT** (le plus rapide sans carte graphique, en 4 étapes, avec moins de détails). En « Automatique », Jayth choisit
  selon l'ordinateur. Sans carte graphique, FLUX.2 met environ 11 minutes par image (mesuré sur un portable avec un i5 à
  4 cœurs).
- La première fois, il faut l'installer (environ 5 Go, une seule fois) : avec **Installer** sur la carte qui apparaît
  dans le chat quand l'agent en a besoin (ensuite, **Continuer**), ou dans **Paramètres › Images**. On voit la
  progression, on peut annuler et l'installation reprend si elle est interrompue. **Retirer** supprime ses fichiers.
- Durée : avec une carte graphique, moins d'une minute par image ; sans carte graphique, plusieurs minutes (c'est
  pourquoi, sans carte graphique, les images sont créées en 512 px). Se change dans Paramètres › Images › « Taille des
  images ».
- Il ne sert que si le modèle de texte actif ne crée pas d'images lui-même (aujourd'hui, aucun de ceux qui fonctionnent
  avec llama.cpp ne le fait). Se désactive avec « Autoriser l'agent à créer des images ».
- Chaque image est une action d'écriture : selon le mode d'autorisation, elle doit être approuvée avant d'être créée, et
  elle peut être annulée.
- Pour les graphiques de données, l'agent utilise Python, et pour les diagrammes, du SVG sur le canevas.

## Vidéos

L'agent monte des vidéos MP4 sur l'ordinateur lui-même, sans rien installer de plus : scène par scène, chacune avec une
image (ou un fond de couleur), un titre, un texte en bas et sa voix off, et avec une musique de fond qui baisse toute
seule pendant qu'on parle. Il assemble ce qu'il crée séparément (images, voix et musique) ou vos propres fichiers
(photos, captures d'écran, logos, audios). Demandez-le ainsi : « faites-moi une vidéo verticale pour TikTok de ma
boulangerie, avec trois scènes, une voix et de la musique ».

- Formats : 16:9 (YouTube, présentations), 9:16 (Reels, TikTok, Shorts) ou 1:1. Les images d'une autre proportion
  s'affichent en entier sur un fond assombri. Elles sont créées en 1080p ; aussi en 720p ou 4k sur demande.
- Chaque scène dure le temps de sa voix off ; ce qui est raconté apparaît aussi en bas en sous-titres, phrase par
  phrase. Il y a un fondu entre les scènes, et les images bougent lentement (en avant, en arrière ou sur le côté).
- Cela prend à peu près la durée de la vidéo, plus le temps de la voix. Elle est enregistrée dans le dossier « videos »
  du dossier de travail et s'ouvre depuis le chat ou l'explorateur de fichiers.

## Transcrire de l'audio et de la vidéo

L'agent convertit en texte n'importe quel enregistrement ou vidéo (réunions, cours, entretiens, notes vocales), même de
plusieurs heures : « transcris cette réunion et liste les tâches ». Il enregistre le texte avec l'heure de chaque
paragraphe dans « transcripciones » et, si vous le demandez, les sous-titres (`.srt`). Tout se passe sur l'ordinateur,
avec la même reconnaissance vocale que la dictée ; avec une carte NVIDIA, c'est plusieurs fois plus rapide.

## Examiner beaucoup de documents
Pour extraire les mêmes données de nombreux fichiers (contrats, factures, CV, rapports… ; Word, Excel, PDF, même numérisés,
images et texte) : « examine les contrats de ce dossier et fais un Excel avec l'autre partie, la date de fin… ».
- Il lit les documents **un par un**, chacun séparément : cela marche aussi bien avec 5 qu'avec 500, et avec de petits modèles.
- Il crée un Excel (ou CSV) avec une ligne par document, une feuille **Citations** avec la phrase exacte d'où vient chaque
  donnée et, sur demande, des feuilles à part (ceux qui expirent entre deux dates, montants supérieurs à un chiffre…).
- Si chaque document contient **plusieurs lignes** (les produits d'une commande, les lignes d'une facture), elles vont dans leur propre
  feuille, une par ligne, avec les noms de ta liste de prix ou de produits si tu l'indiques. Ce qui n'y figure pas est signalé.
- Pour les commandes, la colonne **Valable** indique celles qui ne comptent pas parce qu’un autre message les corrige, les répète ou les annule.
- Jayth vérifie que chaque citation, date et chiffre figure bien dans le document, et fait lui-même les calculs de dates. Ce
  qui ne concorde pas est signalé dans la colonne **À vérifier** : regardez l'original. Cela ne remplace pas un professionnel.
- Il les compare aussi entre eux : il signale le document auquel manque une donnée que presque tous ont, ou le chiffre qui
  ne ressemble pas aux autres (sur une page numérisée, souvent un zéro mal lu).
- Les listes demandées (« dis-moi lesquels expirent entre janvier et mars ») sont tirées du tableau par Jayth, pas par le
  modèle. Et si la réponse cite quelque chose qui n'est pas dans les documents, ou en oublie un, il la fait corriger.
- En cas d'interruption (l'ordinateur s'éteint, vous appuyez sur Arrêter), redemander la même chose **reprend où il en était**.
- C'est long : sans carte graphique, d'une à trois minutes par document de quelques pages. On peut le laisser la nuit : tant
  que Jayth travaille, l'ordinateur ne se met pas en veille tout seul (sauf si on ferme l'écran) ; mieux vaut le brancher.

## Calculs avec des tableaux
« Avec ces commandes, la liste de prix et le stock, dis-moi combien facturer à chaque client et ce qu'il faut acheter. » L'agent
additionne, regroupe et croise plusieurs fichiers Excel, CSV ou LibreOffice, et met chaque résultat dans une feuille d'un nouvel Excel.
- C'est **Jayth** qui fait le calcul en lisant les fichiers : le modèle dit seulement quel calcul il veut. Il ne recopie pas les
  nombres : il ne saute donc pas de lignes et ne change pas les chiffres. Pas besoin d'Excel ni de Python.
- Si un élément est dans un tableau et pas dans l'autre (un produit sans prix, un ingrédient absent du stock), il le dit.
- Tes fichiers ne sont pas modifiés : le résultat va dans un nouveau. « Tomate » et « tomate », ou « Pérez » et « Perez », c'est pareil.
- Si une commande dit « pains au lait » et ta liste « Pain au lait », il les croise quand même et te dit quels noms il a rapprochés.
- Utile aussi pour la paperasse : avec vos **factures et paiements**, ce qui reste à payer, combien vous devez à chaque fournisseur
  et ce qui arrive à échéance ; avec les **devis de plusieurs fournisseurs**, le prix à l'unité et le plus avantageux ; et dans les
  vôtres, la remise et le total. Il signale la facture en double et celle dont le total ne correspond pas.
- Si vous demandez ensuite une autre feuille, il l'ajoute au même classeur. Il n'écrase jamais un des vôtres : il change le nom.

## Connaissances

Dans **Paramètres › Connaissances**, on choisit des dossiers (notes, documents, projets) et l'agent y cherche par le
sens, pas seulement par mots exacts (« combien a coûté la réparation de la bagnole ? » trouve la note de la facture de
la voiture), sans avoir à les lire en entier : idéal avec les modèles locaux, qui ont peu de mémoire de conversation. Il
le fait avec un petit moteur de recherche qui fonctionne sur l'ordinateur (Qwen3-Embedding 0.6B, 640 Mo, un seul
téléchargement) et comprend le français, l'espagnol, l'anglais, le portugais et bien d'autres langues. Il prend en
charge le texte, le code, Markdown, Word, Excel, PowerPoint, PDF (même numérisés), LibreOffice, EPUB et RTF.

- **Recherche par le sens :** **Installer** (une fois).
- **Dossiers de connaissances :** **Ajouter un dossier…** et **Retirer**.
- **Index :** combien de fichiers et de fragments il contient et quand il a été mis à jour ; **Mettre à jour l'index**
  (ne relit que ce qui est nouveau ou modifié) et « Mettre à jour l'index à l'ouverture de Jayth ».
- Si un dossier se trouve sur un disque qui n'est pas connecté, ce qui a déjà été lu est conservé pour quand vous le
  reconnecterez.
- L'agent ne l'utilise que lorsque c'est nécessaire (p. ex. « d'après mes notes… ») et cite le fichier d'où vient chaque
  information.

## Contrôle de l'ordinateur et autres programmes

L'agent peut ouvrir des programmes et des fichiers, lire les boutons et les champs de n'importe quelle fenêtre
(accessibilité du système), cliquer, faire glisser, écrire, appuyer sur des raccourcis, gérer les fenêtres, utiliser le
presse-papiers et faire des captures de l'écran ou d'une fenêtre ; avec plusieurs écrans, de celui qu'il faut. Pendant
qu'il a le contrôle, on voit une lueur sur les bords de l'écran et son pointeur. Cela s'active ou se désactive dans
**Paramètres › Outils › Autoriser le contrôle de l'ordinateur**. Sous macOS, il faut accorder à Jayth les autorisations
**Enregistrement de l'écran** et **Accessibilité** (Réglages Système › Confidentialité et sécurité). Sous Linux avec
X11, cela fonctionne tel quel (pour lister les fenêtres, il faut `wmctrl` ou `xdotool`). Sous Wayland, la capture
utilise `grim`, `gnome-screenshot` ou `spectacle` ; la souris et le clavier, `dotool` ou `ydotool` ; les fenêtres se
gèrent sous Sway, Hyprland et KDE (avec `kdotool`), pas sous GNOME. Lire et cliquer sur les boutons par l'accessibilité
fonctionne pareil dans les deux cas ; s'il manque quelque chose, Jayth indique quoi installer.

## Modèles

- **Modèles** (menu du profil, ou Paramètres › Modèles › Gérer les modèles…) : liste des modèles installés avec leur
  type, leur variante et leur taille. **Utiliser celui-ci**, **Ajouter un modèle…**, **Localiser…** (si vous avez
  déplacé le fichier), **Rechercher dans un dossier…**, **Ouvrir le dossier**, **Retirer de la liste** et **Supprimer
  des fichiers…**.
- **Ajouter un modèle** (assistant) : catalogue de modèles ouverts de Hugging Face, marqués selon qu'ils tiennent ou non
  sur l'ordinateur (Agent = utilise des outils ; Vision = comprend les images ; Raisonnement = réfléchit avant de
  répondre) et, en tapant dans la recherche, ceux de n'importe quel auteur, un dépôt saisi à la main (utilisateur/Modèle-GGUF), votre propre fichier .gguf ou un dossier avec le modèle
  original (config.json + .safetensors), que Jayth convertit en GGUF sur l'ordinateur. On choisit la quantification
  (celle recommandée est marquée) et, si elle existe, « Lui permettre de voir les images » (vision), pour que le modèle
  voie les images et les captures.
- **IA gratuite dans le cloud** (assistant de configuration, idéal sur les ordinateurs sans carte graphique) : la première option de « Choisissez le modèle ». On choisit le service (Gemini de Google ou Groq), **Ouvrir la page de la clé**, on crée la clé gratuite, on la colle et **Tester** : Jayth choisit un modèle rapide, vérifie qu'il répond et l'enregistre comme service dans **Modèles par API…** (la clé, chiffrée). Sur un ordinateur sans carte graphique qui accélère (ou un Mac à puce Apple de moins de 16 Go), l'assistant la recommande et la laisse cochée. Les actions ont toujours lieu sur l'ordinateur avec les mêmes autorisations ; les offres gratuites ont des limites quotidiennes et peuvent utiliser ce qui est envoyé pour améliorer leurs produits, donc pour des données privées mieux vaut un modèle local.
- **Modèles par API…** : OpenAI, Claude, Gemini, Ollama, LM Studio, Magnitude ou un autre serveur compatible avec OpenAI (y
  compris le vôtre avec llama.cpp, vLLM ou SGLang, sur votre réseau ou via Tailscale : Jayth le traite comme votre
  propre serveur, sans clé). Aussi
  dans **Paramètres › Modèles › Fournisseur** (URL, nom du modèle et clé). Avec un modèle par API, Jayth demande au
  service combien de contexte et de sortie ce modèle accepte et utilise ces valeurs (la conversation, jusqu'à 200 000
  tokens par étape pour contenir la dépense ; cela se change dans Paramètres › Modèles), s'adapte tout seul si le
  service refuse un paramètre et propose à l'agent des **sous-agents** : des sous-tâches effectuées par d'autres copies
  du modèle, plusieurs à la fois, dont seul le rapport revient. L'agent décide de ce que chaque sous-agent peut faire
  (seulement lire et rechercher, modifier aussi des fichiers dans certains dossiers précis, ou en plus exécuter des
  commandes) et en répond : ce que fait le sous-agent est visible dans le chat, peut être annulé et, s'il a besoin d'une
  autorisation de l'utilisateur, elle lui est refusée et c'est l'agent qui s'en charge. Cette délégation demande
  l'autorisation à l'utilisateur comme le ferait l'action équivalente. La même boîte de dialogue affiche la
  **consommation** de chaque service enregistré : requêtes, tokens et coût approximatif d'aujourd'hui, des 30 derniers
  jours et au total, par modèle ; les limites du compte d'après la dernière réponse du service ; le solde, si le service
  le fournit (OpenRouter, DeepSeek) ; et elle signale les modèles nouveaux ou retirés. **Consommation officielle** ouvre
  la page du service avec le chiffre et le forfait réels (Jayth ne compte que ce qui a été envoyé depuis cet ordinateur)
  et **Prix d'un modèle…** sert à saisir le prix d'un modèle que Jayth ne connaît pas. Dans le chat, chaque tour avec un
  modèle par API se termine en indiquant combien de tokens il a consommés et leur coût approximatif. Ces services
  réfléchissent sans le montrer et livrent chaque action d'un seul coup ; le chat peut donc passer un moment à indiquer
  que le service prépare la réponse ; si une requête reste bloquée, Jayth l'interrompt et demande au modèle de
  continuer.
- **À la mesure de chaque modèle :** les étapes, la longueur des réponses, la quantité de texte reçue de chaque action,
  les images mémorisées et le nombre de fichiers lus à la fois sont calculés selon le modèle utilisé : un modèle plus
  capable travaille à plus grande échelle sans rien régler. Si vous fixez une valeur dans Paramètres, c'est la vôtre qui
  compte.
- **Démarrer ou arrêter le modèle :** pastille du modèle › **Moteur**, ou le bouton **Démarrer le modèle** de l'avis.
  Démarré, il occupe de la mémoire et répond immédiatement ; arrêté, il la libère.
- Les téléchargements affichent le pourcentage, la vitesse et le temps restant, reprennent s'ils sont interrompus et
  sont vérifiés avec SHA-256.
- Si une nouvelle version de l'un de vos modèles est publiée, Jayth vous prévient (se désactive dans Paramètres › Mises à jour).

## De quel ordinateur ai-je besoin ?

La rapidité de l'agent dépend de l'ordinateur : le modèle lit (message, instructions, fichiers) et écrit avec le
processeur ou la carte graphique. **Minimum :** processeur 4 cœurs (2018 ou plus récent), 8 Go de RAM (16 recommandés),
environ 10 Go libres et de petits modèles comme Gemma 4 E4B ; sans carte graphique, il lit environ 22 tokens/s et en
écrit environ 5 (mesuré sur un i5-8250U), et la première réponse de chaque conversation peut prendre quelques minutes.
**Recommandé :** 16 Go ou plus et une carte graphique de 8 Go (NVIDIA, AMD ou Intel Arc) ou un Mac à puce Apple avec
16 Go, pour des modèles moyens (8–14 B), plusieurs fois plus rapide. **Idéal :** carte graphique de 16–24 Go ou Mac avec
32 Go ou plus, pour de grands modèles (27–32 B), les meilleurs comme agents. **Sans limites :** stations de travail ou
serveurs avec beaucoup de RAM (de 256 Go à plus de 1 To) et plusieurs cartes graphiques, un Mac Studio avec 192–512 Go
ou plusieurs ordinateurs ensemble, pour des modèles énormes (Qwen3.5 397B, GLM-5, DeepSeek V4 ou Kimi K3, qui occupe à
partir de 466 Go en 1 bit) : Jayth répartit le modèle entre cartes graphiques et RAM et, avec **Grosses machines et
plusieurs ordinateurs** (Paramètres › Performances), aussi entre plusieurs ordinateurs du réseau. Sans ordinateur
puissant, un modèle par API
(Claude, Gemini, OpenRouter) est rapide sur n'importe quel ordinateur, en payant le service. Si c'est lent : un modèle
plus petit, **Optimiser pour cet ordinateur** ou un modèle par API.

## Moteur et performances

Jayth télécharge la version officielle de llama.cpp adaptée à l'ordinateur : Metal sur Mac avec Apple Silicon, CUDA pour
NVIDIA, Vulkan pour AMD ou Intel Arc, ou CPU. Dans **Paramètres › Performances** : **Changer ou mettre à jour le
moteur…**, **Préchauffer au démarrage du modèle**, **Mémoire de la conversation (contexte)** (par défaut
**Automatique** : tout le contexte que le modèle accepte d'origine, réduit si sa mémoire ne tient pas sur l'ordinateur ;
avec **Contexte compressé**, il en tient deux fois plus, voire davantage ; en automatique, Jayth ne
compresse que si le contexte complet ne tient pas), **Arrêter le modèle s'il est inutilisé
pendant**, et dans **Paramètres du moteur** : Threads CPU, Threads en lecture (automatique : sans carte graphique, lit avec tous les threads du processeur), Couches sur le GPU (l'automatique répartit le modèle entre le
GPU et la RAM), Taille de lot, Contexte compressé, Flash attention, Accélération de l'écriture, mmap, verrouillage en
RAM et le port local. Les changements du moteur s'appliquent au redémarrage du modèle (**Redémarrer le modèle**). Le
journal du moteur se trouve dans **Paramètres › Journal du modèle**.

- **Accélération par carte graphique :** Jayth détecte la carte de l'ordinateur et choisit tout seul le moteur adapté :
  CUDA pour NVIDIA (version 13 ou 12 selon le pilote et l'âge de la carte), Vulkan pour les cartes AMD et Intel Arc
  dédiées, Metal sur les Mac avec Apple Silicon, ou le processeur si aucune carte ne peut aider (les puces intégrées
  sont souvent plus lentes que lui). Le moteur répartit tout seul le modèle entre la carte et la RAM. Si plus tard
  l'ordinateur a une carte que le moteur n'exploite pas, Jayth propose d'installer le moteur accéléré en un clic
  (désactivable avec « Proposer le moteur accéléré »). Si la carte échoue à charger un modèle (par exemple, faute de
  mémoire), Jayth le démarre sur le processeur et prévient. Cette page indique ce qui accélère le modèle et combien de
  couches sont sur la carte. « Changer ou mettre à jour le moteur… » permet de le choisir à la main et de le mettre à
  jour vers la dernière version.
- **Optimiser pour cet ordinateur** (Paramètres › Performances) : au lieu d'estimer, mesure réellement avec le modèle
  actif (quelques minutes, le modèle étant arrêté pendant ce temps) : teste les threads et flash attention avec
  llama-bench ainsi que l'« Accélération de l'écriture » (décodage spéculatif : **MTP**, pour les modèles qui intègrent
  ces couches comme Qwen 3.5 et 3.8, et **n-grammes**, qui accélère la réécriture de code ou de texte), et conserve le
  réglage le plus rapide. Le résultat s'affiche en dessous (« lit … tok/s · écrit … tok/s »). L'« Accélération de
  l'écriture » se choisit aussi à la main dans Paramètres du moteur.
- **Partager le modèle avec vos autres ordinateurs** (Paramètres › Performances) : le modèle d'un ordinateur puissant
  s'utilise depuis un autre Jayth, ou depuis tout programme compatible avec OpenAI, sur votre réseau. **Copier
  l'adresse** et **Copier la clé** donnent ce qu'il faut saisir sur l'autre ordinateur, dans Paramètres › Modèles ›
  Fournisseur. La clé est toujours demandée, et le partage s'arrête quand vous fermez Jayth ou arrêtez le modèle.
  Il répond à plusieurs personnes à la fois, autant que le contexte du modèle peut en contenir (jusqu'à 8 ; le nombre
  s'affiche dans cette même option) ; la vitesse de l'ordinateur se partage entre ceux qui posent une question à ce moment-là.
- **Mémoire :** au démarrage du modèle, Jayth prévient s'il ne tient pas sur l'ordinateur (il sera très lent et mieux
  vaut une variante plus petite) ou si, à ce moment-là, d'autres programmes occupent la mémoire. La mémoire que
  llama.cpp garde des conversations précédentes s'ajuste d'elle-même à ce qui reste, pour ne pas en priver le modèle.

## Paramètres

Ils s'ouvrent depuis le menu du profil (**Paramètres**). Les changements s'enregistrent automatiquement. Chaque option n'affiche que son nom : l'explication apparaît au survol du **?** placé à côté, et un clic dessus la déplie en dessous. En haut, « Rechercher un paramètre » trouve n'importe quelle option par son nom ou son explication (et déplie les explications correspondantes). Pages et
options (avec leur nom exact) :
- **Général :** « Langue de l'interface », « Thème », « Taille du texte », « Animations (apparition des messages, barre
  latérale, notifications) », « Barre de titre intégrée à la fenêtre » (Windows uniquement).
  - **Éditeur de Jayth Code :** « Enregistrement automatique des fichiers ».
  - **Démarrage et fenêtre :** ouvrir Jayth au démarrage du système (réduit dans la zone de notification), « Démarrer le
    modèle à l'ouverture de Jayth », « À la fermeture de la fenêtre, continuer à fonctionner dans la zone de
    notification », « M'avertir quand l'agent a besoin de mon approbation », « Raccourci de la fenêtre rapide ».
- **Personnalisation :** « Comment voulez-vous qu'il vous appelle ? », « Que doit savoir Jayth sur vous ? », « Comment
  voulez-vous qu'il réponde ? », « Langue des réponses », « Instructions supplémentaires pour l'agent ».
  - **Mémoire :** « Utiliser la mémoire (retenir des choses entre les conversations) », la liste des souvenirs (ajouter,
    modifier ou supprimer) et **Effacer toute la mémoire**.
- **Voix :** « Voix pour la lecture à voix haute » : Automatique (la meilleure disponible sur l'ordinateur pour lire de
  façon fluide : si le modèle de texte parle aussi, lui ; sinon le modèle vocal s'il est téléchargé —sans carte
  graphique, les voix naturelles, plus rapides, sauf si vous choisissez une voix pour cette langue— ; sinon les voix
  naturelles ; sinon celle du système), Modèle vocal (ZONOS3, VoxCPM2…), Naturelle (Kokoro), Microsoft Azure avec votre
  clé, Serveur vocal par API (compatible OpenAI) ou celle du système ; « Type de voix » (femme ou homme), « Vitesse de
  lecture » et **Tester la voix** avec sa « Langue du test » (indique quelle voix sera utilisée et pourquoi). Jayth lit
  chaque réponse dans sa langue et comme le dirait une personne : il ne lit pas le code (il signale qu'il y en a), d'une
  commande il dit le programme et l'action, d'un chemin ou d'un site seulement le nom, les tableaux ligne par ligne et
  chaque point d'une liste comme une phrase ; abréviations, unités et dates en entier ; les noms de fichier avec leur
  extension ; ce qui est dans une autre langue (une commande, une phrase en anglais entre guillemets) sonne dans cette
  langue avec la même voix ; et il marque des pauses mesurées entre les phrases et les paragraphes.
  - **Modèles vocaux** (llama.cpp, le même moteur que les modèles de texte) : « Modèle vocal » (ZONOS3 Mini, de
    Zyphra, 2 Go : femme et homme dans la plupart des langues —Ximena et Rodrigo en espagnol, Leonor et Thiago en
    portugais, Ginevra et Lorenzo en italien, Liesel et Wolfgang en allemand, Gaspard en français, plusieurs en
    anglais— et clonage ; VoxCPM2, d'OpenBMB, 3,6 Go : conçoit aussi des voix à partir d'une description ; Qwen3-TTS,
    d'Alibaba, 2,5 Go : clonage uniquement, en 10 langues, et plus lent), **Télécharger le modèle vocal**, **Installer
    le moteur** s'il manque, **Supprimer le modèle vocal** et « Voix en <langue> » (pour la langue du test : une voix
    du modèle ou l'une de Mes voix ; Automatique choisit selon le type de voix). Tout fonctionne sans internet ; sans
    carte graphique, ZONOS3 est un peu plus lent que le temps réel.
  - **Mes voix** : **Créer ma voix…** (l'enregistrer en lisant un texte court, ou choisir un fichier audio ou vidéo ;
    avec un nom, une langue, un type, **Écouter** pour vérifier l'enregistrement et la confirmation que c'est votre
    voix ou que vous avez l'autorisation), **Concevoir une voix…** (avec VoxCPM2, en la décrivant, p. ex. « A young
    woman, warm and calm ») et **Supprimer cette voix**. Lors de l'enregistrement ou du choix du fichier, Jayth
    vérifie l'enregistrement (quantité de voix utile, son faible, saturé ou bruit de fond) et donne des conseils
    concrets avant de la sauvegarder ; à la sauvegarde, il prépare une copie propre pour les modèles qui clonent (sans
    longs silences ni bourdonnement, à un volume normal), et à la lecture il l'ajuste au volume des autres voix. Avec
    une voix sélectionnée dans la liste : **Écouter l'enregistrement**, **Tester la lecture** (une phrase avec cette
    voix) et **L'utiliser pour lire**. Une fois créée, elle est choisie pour lire dans sa langue : le bouton d'écoute
    de chaque réponse lit avec elle et l'agent peut créer des audios avec votre voix. Elles sont stockées dans le
    dossier de données (voces/) et utilisées avec les modèles qui clonent ou avec un serveur par API qui le permet.
  - **Serveur vocal par API** : « Adresse du serveur vocal » (p. ex. http://192.168.1.20:8080/v1 : OpenAI, ou un
    llama-server avec un modèle vocal sur un autre ordinateur du réseau, qui clone aussi Mes voix), « Clé du serveur
    vocal », « Modèle sur le serveur » et « Voix sur le serveur ».
  - **Voix naturelles** (Kokoro) : **Préparer les voix naturelles** (environ 400 Mo ; espagnol, anglais, portugais,
    français et italien), **Réinstaller les voix naturelles** et **Supprimer les voix naturelles**. Azure : « Clé Azure
    Speech » et « Région Azure Speech ». Si la voix choisie ne démarre pas, la voix du système lit et la raison est
    indiquée.
  - **Dictée** : « Langue de la dictée » (par défaut celle de l'interface, ou détection automatique) et « Précision de
    la dictée » : les modèles Whisper, du moins au plus précis et lent (Tiny, Base, Small, Medium, Turbo et Large-v3) ;
    par défaut « Automatique », qui choisit selon le processeur et la mémoire de l'ordinateur (p. ex. Medium sur un
    portable à 4 cœurs). Le modèle choisi est téléchargé la première fois qu'il est utilisé, et les modèles de dictée se
    mettent aussi à jour depuis Paramètres › Mises à jour. Avec une carte NVIDIA ayant de la mémoire libre, la dictée
    l'utilise et va plus vite.
  - **L'agent crée aussi de l'audio** : si vous le lui demandez, il convertit un texte en fichier audio avec une voix
    (narrations, voix off, voix pour des vidéos), vous indique les voix disponibles et crée de nouvelles voix (conçues
    ou clonées à partir d'un audio ; vous confirmez chaque clonage).
- **Modèles :** le modèle actif, **Gérer les modèles…**, **Ajouter un modèle…**, **Assistant de configuration…** et
  « Dossier où sont téléchargés les modèles ».
  - **Fournisseur :** « Quel moteur l'agent utilise-t-il ? » (local ou serveur externe), « URL du serveur externe (se
    termine par /v1) », « Nom du modèle sur ce serveur », « Clé API (si le serveur l'exige) » et **Tester la
    connexion**. La clé est enregistrée chiffrée sur l'ordinateur, pas dans le fichier des réglages.
  - **Dépenses des modèles par API :** « Alerter si une conversation dépasse (US$) », « Alerter si la dépense du jour
    dépasse (US$) » « En cas d'alerte, mettre la tâche en pause jusqu'à ce que tu dises de continuer » et « Conversation
    envoyée à chaque étape, au maximum ».
- **Génération :** « Réfléchir en profondeur par défaut (meilleures réponses, plus lent) », « Paramètres
  d'échantillonnage » (recommandés pour le modèle actif ou personnalisés), « Température », « Longueur maximale de
  chaque réponse (tokens) » (automatique : tout ce que le modèle permet).
  - **Échantillonnage avancé :** « Top-p », « Top-k », « Min-p », « Pénalité de répétition », « Graine » et **Rétablir
    les valeurs recommandées**.
- **Performances :** **Changer ou mettre à jour le moteur…**, « Préchauffer au démarrage du modèle », « Mémoire de la
  conversation (contexte) », « Arrêter le modèle s'il est inutilisé pendant ».
  - **Paramètres du moteur :** « Threads CPU », « Threads en lecture », « Couches sur le GPU », « Taille de lot », « Contexte compressé »,
    « Flash attention », « Charger le modèle avec mmap (démarrage plus rapide) », « Verrouiller le modèle en RAM
    (empêche le système de le déplacer sur le disque) », « Port local du moteur ».
  - **Grosses machines et plusieurs ordinateurs :** « Répartir le modèle avec d'autres ordinateurs du réseau » (une
    adresse IP:port par ligne), « Prêter cet ordinateur à un autre Jayth » (bouton **Prêter cet ordinateur** /
    **Arrêter de le prêter** ; démarre le serveur RPC de llama.cpp, sans mot de passe : uniquement sur des réseaux de
    confiance), « Port pour prêter cet ordinateur » et « Arguments supplémentaires du moteur (avancé) » (p. ex.
    `-sm row -ts 3,1`, `--numa distribute`, `-ot exps=CPU` ; ils ne permettent pas de changer le modèle, l'adresse ni
    le port).
  - **Téléchargements :** « Connexions simultanées lors du téléchargement des modèles ».
  - « Partager le modèle avec vos autres ordinateurs », avec **Copier l'adresse** et **Copier la clé**.
- **Agent et autorisations :** « Autorisations par défaut », « Dossier de travail du mode Chat », « Commandes
  autorisées sans demander », « Si vous ne répondez pas à une autorisation » (attendre, ou refuser au bout de 5, 10,
  30 ou 60 minutes et continuer) et « Autorisations accordées pour toujours » (avec **Les oublier**).
  - **Limites :** « Nombre maximal d'étapes par tâche », « Durée maximale de chaque commande », « Texte maximal que le
    modèle reçoit de chaque action », « Envoyer les captures et images au modèle (s'il a la vision) », « Images récentes
    mémorisées ». Celles en « automatique » sont calculées selon le modèle (cliquez sur le **?** pour voir la valeur
    actuelle).
- **Outils :** « Autoriser l'accès à internet (rechercher, lire des pages et télécharger) », « Autoriser le contrôle de
  l'ordinateur (souris, clavier, captures) », « Outils chargés » (par défaut, uniquement ceux dont chaque tâche a
  besoin : l'agent a sous la main les outils de base et active les autres groupes — web, navigateur, contrôle du PC,
  documents, Python, images, agenda et chaque connecteur — quand il en a besoin ; ainsi, le modèle local a plus de
  mémoire et répond plus vite).
  - **Outils disponibles :** chaque outil de l'agent peut être désactivé séparément.
  - **Recherche web :** « Moteur de recherche » (automatique avec DuckDuckGo et Bing, sans clé ; Brave Search ou SearXNG),
    « Clé Brave Search », « URL de SearXNG ».
  - **Services avec votre compte :** des fiches pour connecter des services en ligne (**Connecter**, **Déconnecter**,
    **Configurer Google…**).
  - **Connecteurs MCP :** modèles prédéfinis, ajouter (**Ajouter et tester**), tester et retirer des connecteurs.
- **Connaissances :** recherche par le sens (**Installer**), dossiers (**Ajouter un dossier…**, **Retirer**), index
  (**Mettre à jour l'index**) et « Mettre à jour l'index à l'ouverture de Jayth ».
- **Images :** « Autoriser l'agent à créer des images ».
  - **Modèle d'image :** « Modèle choisi » (Automatique, FLUX.2 [klein] 4B, Z-Image Turbo ou Segmind Vega RT), son état
    et **Installer**, **Annuler** ou **Retirer**.
  - **Images créées :** « Taille des images » (Automatique, 512, 768 ou 1024 px) et « Dossier où elles sont enregistrées ».
- **Musique :** l'agent crée des chansons (voix et accompagnement) ou de la musique sans paroles pour des vidéos, des
  présentations ou des publicités quand vous le lui demandez, sur votre ordinateur et sans internet. Avec une carte
  graphique, cela prend quelques minutes ; sans, il utilise un mode rapide (qualité un peu moindre) et met environ
  6 minutes pour 20 secondes de musique. « Modèle musical » : YuE2 3B (5 Go, usage non commercial uniquement) ou
  MiniMax Music 3 (15 Go, meilleure qualité, usage commercial permis en affichant son nom ; mieux avec une carte
  graphique de 16 Go), avec **Télécharger le modèle musical**, **Installer le moteur** s'il manque et
  **Supprimer le modèle musical** ; il prévient si l'ordinateur a peu de mémoire. Il n'imite pas d'artistes réels et
  ne copie pas de chansons : le style se décrit avec des genres, un tempo, des instruments et une voix, et les paroles
  sont originales.
- **Données et confidentialité :** « Ce qui sort de cet ordinateur » (ce que chaque service reçoit avec les réglages
  actuels) et « Sur cet ordinateur » : le dossier de données (**Ouvrir le dossier**).
  - **Conversations :** **Exporter les conversations (Markdown)…**, libérer l'espace occupé par les images inutilisées
    et supprimer toutes les conversations.
- **Journal du modèle :** le journal du moteur llama.cpp (pour diagnostiquer) et **Mettre à jour**.
- **Raccourcis clavier :** la liste des raccourcis.
- **Mises à jour :** tout ce qui se met à jour, au même endroit.
  - **Jayth :** la version installée, **Rechercher des mises à jour**, « M'avertir quand une nouvelle version de Jayth
    est disponible » et « Télécharger les mises à jour en arrière-plan et les installer à la fermeture de Jayth ».
  - **Moteurs et modèles :** ce que Jayth utilise en interne pour chaque chose : le moteur des modèles (llama.cpp,
    aussi pour la voix et la mémoire), celui des images (stable-diffusion.cpp), les modèles d'images, de voix et de
    mémoire, et les environnements Python de la dictée, des voix naturelles et de l'analyse de données. « Quand une
    nouvelle version est disponible » : m'avertir (par défaut), l'installer automatiquement en arrière-plan ou rien
    (vous la recherchez vous-même). « Versions précédentes » : conserver la précédente pour pouvoir y revenir (par
    défaut), les supprimer lors de la mise à jour pour gagner de la place ou toutes les conserver.
    **Rechercher de nouvelles versions maintenant** et la liste de ce qui est installé : version, taille, la nouvelle
    version s'il y en a une et les précédentes conservées ; chacun avec son propre mode (Comme le réglage général,
    Automatique, M'avertir ou Uniquement sur demande) et les boutons **Mettre à jour vers…**, **Revenir à…** et
    **Supprimer les précédentes**.
    - Fonctionnement : la recherche a lieu une fois par semaine. Le nouveau s'installe à côté de ce qui fonctionne, on
      vérifie qu'il démarre et seulement alors il est utilisé ; en cas d'échec, vous gardez ce que vous aviez. Pour les
      moteurs, on propose les compilations officielles publiées depuis au moins un jour ; les nouveaux modèles arrivent
      par le catalogue du projet (sans attendre une version de Jayth) et les environnements Python passent à des
      versions déjà testées. Tout est téléchargé depuis des sources officielles et vérifié avec SHA-256. Si le modèle
      ne démarre pas avec un moteur fraîchement mis à jour, Jayth revient tout seul au précédent et ne propose plus
      cette version. En revenant à une version précédente, ce composant passe en « Uniquement sur demande ». Une
      compilation personnelle du moteur n'est pas modifiée.
  - **Modèles de texte :** « M'avertir quand une nouvelle version de mes modèles est publiée » (même famille, taille et
    variante ; vous êtes averti, rien ne change tout seul).
- **À propos :** version, auteur et licence (**Voir la licence**, **Politique de marque**), **Mises à jour** et
  **Ouvrir sur GitHub**.
  - **Commentaires :** **Signaler un bug…** et **Suggérer une amélioration…**.
  - **Soutenir Jayth :** **Soutenir Jayth** (ouvre la page avec les façons de soutenir le projet) et **Mettre une étoile sur GitHub**.

## Personnalisation et mémoire

Dans **Personnalisation**, on indique à l'agent comment vous appeler, ce qu'il doit savoir de vous, comment répondre
(style), dans quelle langue répondre (Automatique = la langue de votre message) et des instructions supplémentaires. La
**mémoire** conserve des préférences durables d'une conversation à l'autre (l'agent les enregistre quand vous les lui
dites, p. ex. « j'utilise pnpm ») ; elle se consulte, se modifie ou s'efface dans Personnalisation › Mémoire et peut
être désactivée. Le chat temporaire ne l'utilise pas.

## Assistants et compétences

Menu du profil › **Assistants et compétences**. Un **assistant** est un agent avec ses propres instructions et fichiers
de référence (p. ex. « Correcteur de style ») ; il se choisit avec **+ › Utiliser un assistant** dans la zone de texte.
Une **compétence** est une procédure que l'agent utilise quand elle correspond à la tâche (p. ex. « Rédiger des rapports
de synthèse et les livrer en Word ») ; les compétences se créent, s'importent, s'activent ou se désactivent dans
l'onglet Compétences (**Ajouter des exemples** en ajoute quelques-unes à titre d'exemple).
**Importer…** accepte un dossier avec `SKILL.md`, un `.md` seul ou un `.zip` comme ceux des boutiques de compétences
(y compris des lots de plusieurs) ; si l'une contient des phrases typiques d'injection d'instructions, Jayth le signale.

## Tâches planifiées

Menu du profil › **Tâches planifiées**. Une tâche est une mission que l'agent accomplit seul à l'heure prévue (Une fois,
Chaque jour, Du lundi au vendredi, Chaque semaine les jours choisis ou À intervalles) et il vous prévient quand il a
terminé : **Nouvelle tâche**, nom, ce qu'il doit faire, quand, comment il agit (autorisations), **Exécuter maintenant**
et **Voir le dernier résultat**. Les tâches s'exécutent tant que Jayth est ouvert (y compris dans la zone de
notification). L'agent peut aussi les planifier si on le lui demande. Si une tâche échoue (pas d'Internet, le modèle ne
répond pas…), Jayth réessaie au bout de 2, 10, 30 et 120 minutes avant d'abandonner, et vous prévient.

## Fenêtre rapide

Une petite barre pour poser une question à Jayth depuis n'importe quel programme : raccourci **Ctrl+Alt+J** (se change
ou se désactive dans Paramètres › Général › Raccourci de la fenêtre rapide) ou **Question rapide** dans la zone de
notification. **Avec capture** joint une image de ce qui était à l'écran (Ctrl+S). Entrée envoie, Échap ferme.

## Connecteurs MCP et recherche web

- **Connecteurs MCP** (Paramètres › Outils) : ils étendent les outils de l'agent avec le standard Model Context Protocol
  (fichiers, mémoire, navigateur Playwright, Git, Fetch, GitHub…). Des modèles prédéfinis remplissent le formulaire ; il
  peut s'agir d'un programme de l'ordinateur (commande et arguments ; beaucoup ont besoin de Node.js ou de uv) ou d'un
  service distant (adresse et clé). **Ajouter et tester** les connecte ; si le service demande de se connecter, sa page
  s'ouvre (ensuite, **Se connecter** ou **Se déconnecter** sur sa ligne).
- **Services avec votre compte** (Paramètres › Outils) : tout est facultatif ; Jayth fonctionne en local et sans
  internet. Il existe des fiches pour Higgsfield (images et vidéos IA dans le cloud, avec vos crédits), Notion, Canva,
  Gmail, Google Drive, Google Calendar, Linear, Jira et Confluence, et Hugging Face (sans compte). **Connecter** ouvre
  la page du service dans le navigateur : l'utilisateur s'y connecte et donne son autorisation ; Jayth ne voit jamais le
  mot de passe et conserve l'autorisation chiffrée sur l'ordinateur (elle se renouvelle toute seule). **Déconnecter**
  l'oublie. Gmail, Drive et Calendar demandent d'abord **Configurer Google…** : créer une fois un « ID client OAuth » de
  type « Application de bureau » dans Google Cloud (avec les API MCP activées et l'adresse e-mail comme utilisateur
  test) et coller son ID et son secret ; il sert pour les trois.
- Si une tâche le nécessite, l'agent peut proposer de connecter un service : sa fiche apparaît dans le chat avec
  **Connecter** et, une fois la connexion faite, **Continuer**. Tout ce qui modifie quelque chose dans le compte
  (envoyer, publier, dépenser des crédits) demande toujours une approbation, même en mode Automatique ; la lecture, non.
- **Recherche web :** fonctionne sans rien configurer : DuckDuckGo et, s'il demande une vérification (Jayth ne la contourne pas), Bing via le moteur du navigateur intégré, sans l'afficher. Wikipédia reste le dernier recours. Une clé Brave Search ou votre propre instance de SearXNG sont facultatives.

## Langue de l'interface

Jayth est disponible en espagnol, anglais, portugais (Brésil), français, allemand, italien,
japonais et chinois simplifié. La première fois, il
utilise la langue du système (à défaut, l'anglais) ; elle se change dans **Paramètres › Général › Langue de l'interface** et Jayth propose de
redémarrer pour l'appliquer. La langue dans laquelle répond l'agent est indépendante : par défaut, celle du message de
l'utilisateur (Paramètres › Personnalisation › Langue des réponses).

## Mises à jour

Quand une nouvelle version est disponible, Jayth la télécharge en arrière-plan (le bouton de la barre latérale affiche
« Téléchargement de la mise à jour… % ») sans rien interrompre. Une fois le téléchargement terminé, le bouton devient
**Redémarrer pour mettre à jour** : en cliquant dessus, Jayth se ferme, la nouvelle version s'installe (avec une petite
fenêtre « Mise à jour de Jayth vers la version… ») et il se rouvre. Si on ne clique pas, elle s'installe toute seule à
la fermeture de Jayth. À l'ouverture de la nouvelle version, un avis apparaît avec un lien vers les **Nouveautés**. On
peut vérifier manuellement depuis le menu du profil › **Rechercher des mises à jour** et désactiver le téléchargement
automatique dans Paramètres › Mises à jour. Les conversations, les paramètres et les modèles sont conservés
lors de la mise à jour.

## Où tout est enregistré

- **Paramètres, conversations, moteur et modèles :** Windows `%LOCALAPPDATA%\Jayth`, macOS `~/Library/Application
  Support/Jayth`, Linux `~/.local/share/jayth` (le chemin réel de cet ordinateur figure dans les données de cette
  version).
- **Dossier de travail du mode Chat :** par défaut `Documents/Jayth` ; se change dans Paramètres › Agent et
  autorisations.
- **Dossier des modèles :** se change dans Paramètres › Modèles. Les modèles d'image vont dans son sous-dossier
  `imagen`, et le moteur d'images, à côté de celui de llama.cpp (`runtime/imagen`).
- **Si quelque chose est endommagé :** Jayth garde une copie du fichier endommagé et récupère ce qui peut être lu. Si le
  disque est plein, il le signale et réessaie d'enregistrer tout seul.
- **Mode portable :** un fichier `portable.txt` à côté du programme enregistre tout dans `userdata/`, juste à côté (pour
  une clé USB).
- **Confidentialité :** tout reste sur l'ordinateur ; Jayth n'envoie ni conversations ni fichiers à aucun serveur. Il
  n'utilise internet que pour télécharger des modèles et des moteurs, rechercher des mises à jour et pour les outils web
  que l'utilisateur autorise (ou lorsqu'on utilise un modèle par API, qui reçoit les messages de cette conversation). Les commentaires et rapports ne quittent l'ordinateur que lorsque l'utilisateur appuie sur **Envoyer**.
- **Désinstaller :** Windows, Paramètres › Applications › Jayth › Désinstaller ; macOS, faire glisser Jayth dans la
  Corbeille ; Linux, supprimer l'AppImage. Les données et les modèles ne sont pas supprimés lors de la désinstallation.

## Commentaires et aide

Menu du profil › **Envoyer des commentaires…** ou **Signaler un bug…** (aussi dans Paramètres › À propos) :
l'utilisateur relit le texte avant de l'envoyer. Sous chaque réponse, **Signaler un problème avec cette réponse**. Avec **Envoyer**, le commentaire arrive directement et en privé à l'équipe de Jayth (il n'est pas publié et aucun compte n'est nécessaire) ; **Publier sur GitHub** ouvre plutôt un ticket public sur GitHub. Si Jayth a une erreur inattendue, il l'enregistre sur l'ordinateur (sans chemins personnels) et propose **Envoyer le rapport…** ; il ne l'envoie jamais tout seul. Le
projet se trouve sur https://github.com/Json-Tuiran/jayth.ai (téléchargements dans Releases).

## Problèmes fréquents

- **« Le modèle est arrêté » ou il ne répond pas :** cliquer sur **Démarrer le modèle** (ou écrire : Jayth le démarre
  tout seul). S'il ne démarre pas, le motif apparaît dans l'avis et dans Paramètres › Journal du modèle ; c'est souvent
  un manque de mémoire : choisir une quantification plus petite, réduire la **Mémoire de la conversation (contexte)** ou
  utiliser le **Contexte compressé**.
- **C'est lent :** sur les ordinateurs sans GPU, les grands modèles prennent du temps ; essayer un modèle plus petit,
  baisser l'effort à Faible ou, avec un GPU NVIDIA, vérifier que le moteur est CUDA (Paramètres › Performances › Changer
  ou mettre à jour le moteur…).
- **Il ne trouve pas le modèle (« Je ne trouve pas le fichier… ») :** cliquer sur **Le chercher** ou, dans Modèles, sur
  **Localiser…** ou **Rechercher dans un dossier…**.
- **Il ne voit pas les images :** le modèle a besoin de la vision (projecteur) ; en l'ajoutant, cocher « Lui permettre
  de voir les images ». Vérifier Paramètres › Agent et autorisations › Envoyer les captures et images au modèle.
- **Il ne crée pas d'images ou échoue en les créant :** installer le générateur dans Paramètres › Images et vérifier que
  « Autoriser l'agent à créer des images » est coché. S'il manque de mémoire, choisir une taille plus petite ou FLUX.2
  [klein] et fermer d'autres programmes ; le détail de la dernière tentative se trouve dans le journal `imagen.log` du
  dossier de données.
- **Il ne peut pas utiliser internet ou la souris :** vérifier Paramètres › Outils (accès à internet, contrôle de
  l'ordinateur et liste des outils).
- **Windows affiche « Windows a protégé votre ordinateur » :** le programme d'installation n'est pas encore signé :
  Informations complémentaires › Exécuter quand même. **macOS :** la première fois, clic droit sur Jayth › Ouvrir.
- **L'agent ne permet pas de revenir à un message :** attendre qu'il termine ou l'arrêter ; les messages déjà résumés ne
  peuvent pas être rembobinés (utiliser Nouvelle conversation).
- **Un onglet de l'éditeur affiche ⚠ :** il n'a pas pu être enregistré (fichier en lecture seule ou dossier protégé) ;
  le motif s'affiche en survolant l'onglet avec la souris.

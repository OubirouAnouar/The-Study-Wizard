# Démonstration vidéo · deux minutes

La pile de soutenance utilise des comptes et des volumes distincts du développement. Depuis la racine, avec Docker Desktop ouvert :

```sh
docker compose up -d --no-build --wait
python scripts/prepare_demo.py accounts
docker compose ps
```

Sur le poste Windows du projet, `python` peut être remplacé par `.\.venv\Scripts\python.exe`. Si le terminal ne trouve pas Docker Desktop installé dans le profil utilisateur, exécuter `$env:Path = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin;$env:Path"` dans PowerShell.

Ouvrir [The Study Wizard](http://localhost:8080). Les deux jeux d’identifiants se trouvent dans le fichier privé `.env.demo-accounts` du poste. Les préparer dans le gestionnaire de mots de passe avant d’enregistrer. Cadrer la fenêtre du navigateur et couper l’enregistrement pendant la saisie des identifiants. Sur un nouveau poste, suivre d’abord le démarrage du README.

| Temps | Action à filmer | Résultat à montrer |
| --- | --- | --- |
| 0:00–0:20 | Connexion ADMIN, ouvrir **University guides**, importer [le guide fictif](demo/guide-universitaire.pdf). | Le statut passe à **Ready**, un passage est indexé. |
| 0:20–0:35 | **Log out**, connexion STUDENT, ouvrir **Chat**, choisir **University guides** puis le guide dans **Document**. | Le compte étudiant voit le guide officiel. |
| 0:35–0:55 | Demander « À quelle heure ouvre la bibliothèque le lundi ? ». Cliquer sur **Open page 1**. | La réponse donne neuf heures et cite la première page du guide. |
| 0:55–1:15 | Fermer l’onglet PDF. Dans **My PDFs**, importer [le cours fictif](demo/cours-personnel.pdf). | Le fichier personnel passe à **Ready**. |
| 1:15–1:40 | Revenir dans **Chat**, rouvrir la conversation, choisir **My PDFs** puis le cours. Demander « Que conserve la réplication sur des serveurs distincts ? ». | La réponse mentionne plusieurs copies des données, avec le nom du PDF, la page 1 et l’extrait. |
| 1:40–2:00 | Actualiser la page puis cliquer sur la conversation dans **History**. | Les deux questions, les deux réponses et leurs citations sont relues depuis PostgreSQL. |

La formulation de Groq peut varier. Faire une répétition avec les deux PDF avant la capture pour charger les modèles CPU. Retirer uniquement les documents et la conversation de répétition via les comptes qui les ont créés. Chaque question doit être compréhensible seule.

## Pendant la soutenance

- Si l’interface ne répond pas, vérifier `docker compose ps`, puis ouvrir [la sonde Gateway](http://localhost:8100/health). Relancer un seul service avec `docker compose up -d --no-build --wait NOM`.
- Si le résultat indique un contexte insuffisant, vérifier le corpus, le document sélectionné et son état **Ready**. Reprendre la question exacte ci-dessus.
- Si Groq est indisponible ou son quota atteint, montrer le message de panne et relire une conversation déjà enregistrée en l’identifiant comme telle. Refaire un essai lorsque le fournisseur est disponible.
- Pour la panne contrôlée, depuis la venv Gateway avec Docker dans le PATH, exécuter `python scripts/check_distributed.py`. Cette recette utilise les comptes et PDF fictifs, arrête le Generation du projet final, teste la recherche et l’historique, rétablit Generation puis retire ses données de recette.

## Captures pour le rapport

Conserver les deux captures d’interface ADMIN et STUDENT dans `docs/screenshots`. Le second écran rassemble déjà réponse, page, extrait et historique. Pour justifier le déploiement et les essais, cadrer uniquement les lignes de `docker compose ps`, le résumé Pytest et les lignes « Generation arrêtée » / « RAG après reprise ». Les chiffres exploitables sont dans le tableau de STATUS.

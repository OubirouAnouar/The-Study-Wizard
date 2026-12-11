# Chapitre 3 — Conception de The Study Wizard

## 3.1 Introduction

The Study Wizard doit permettre à un étudiant de poser une question sur ses cours et de retrouver la page qui justifie la réponse. La conception distingue deux parcours. L’import prépare les documents pour la recherche. Le dialogue exploite ensuite les passages autorisés pour produire une réponse vérifiable. Ce chapitre présente l’architecture proposée pour la première version.

## 3.2 Analyse des besoins

Une même interface authentifie l’administrateur et l’étudiant. L’inscription publique ouvre un compte étudiant. L’administrateur publie les guides de l’université, suit leur indexation et peut les retirer. L’étudiant peut choisir ce corpus partagé ou ses propres PDF pour poser une question. Ses conversations et ses documents personnels restent privés.

## 3.3 Choix de l’architecture distribuée

L’extraction d’un PDF, la recherche vectorielle et la génération de texte ont des dépendances et des durées différentes. Quatre services indépendants permettent de modifier l’une de ces opérations tout en conservant le contrat des autres. La passerelle unifie les contrôles d’accès. Ce choix introduit des délais réseau et des possibilités de panne partielle, qui doivent être visibles pour l’étudiant.

## 3.4 Description des composants

L’API Gateway gère les comptes, les droits, les documents et les conversations. Ingestion Service lit les PDF avec PyMuPDF, découpe chaque page en passages et calcule les embeddings. Retrieval Service encode la question dans le même espace vectoriel. Generation Service prépare le prompt, contacte le LLM configuré et contrôle les références retournées. Le frontend React et Tailwind CSS présente le parcours à l’étudiant.

## 3.5 Architecture globale

PostgreSQL conserve les données applicatives. Qdrant contient le texte, les vecteurs et les métadonnées nécessaires à la recherche. La passerelle conserve les PDF sur un volume persistant et fournit les octets demandés après autorisation. Cette répartition permet de retrouver un original indépendamment du fournisseur de génération. [Figure 3.1 — Architecture globale](../conception/diagrams/source/architecture.puml)

## 3.6 Diagramme de cas d’utilisation

Les deux acteurs utilisent la même passerelle. Le compte administrateur est provisionné localement par un script sécurisé. Importer un document déclenche automatiquement son extraction et son indexation. Poser une question mobilise la recherche documentaire. La consultation des sources reste une action explicite de l’étudiant, qui peut examiner le passage dans sa page d’origine. [Figure 3.2 — Cas d’utilisation](../conception/diagrams/source/use_case.puml)

## 3.7 Diagramme de déploiement

Pour la démonstration, Docker Compose regroupera sur un hôte le serveur du frontend, les quatre conteneurs FastAPI et les deux bases. Le navigateur utilisera les ports publiés du frontend et de la passerelle. Les échanges internes utiliseront le réseau Docker. Trois volumes conserveront les PDF, les tables relationnelles et l’index. Le fournisseur de génération pourra être local ou distant. [Figure 3.3 — Déploiement](../conception/diagrams/source/deployment.puml)

## 3.8 Diagrammes de séquence

À l’import, la passerelle valide le fichier, réserve sa référence et conserve l’original. Elle attend la confirmation de l’indexation pour déclarer le document prêt. Un import partiellement indexé reste exclu de toute recherche. [Figure 3.4 — Importation d’un PDF](../conception/diagrams/source/sequence_ingestion.puml)

Pour une question, la passerelle détermine les documents autorisés dans le corpus demandé après avoir vérifié le propriétaire de la conversation. Le retrieval classe leurs passages par pertinence. La génération utilise le contexte retenu et retourne des identifiants vérifiables. La passerelle associe ces identifiants aux pages, puis enregistre le tour. Si le contexte est vide, le système l’indique et évite un appel au LLM. [Figure 3.5 — Question et réponse](../conception/diagrams/source/sequence_rag.puml)

## 3.9 Modèle de données

Les documents et les conversations ont un propriétaire explicite. Les guides UNIVERSITY déposés par un administrateur sont partagés entre étudiants authentifiés. Les PDF PERSONAL restent réservés au déposant. Les anciens liens de module sont facultatifs. Une citation relie un message de l’assistant à un document, à une page et à un passage. Ce passage possède un identifiant stable dans Qdrant. Le lien entre magasins est géré par l’application. Il n’existe pas de transaction commune aux deux bases. [Figure 3.6 — Modèle de données](../conception/diagrams/source/data_model.puml)

## 3.10 Communication interservices

La V1 prévoit des requêtes REST synchrones. Les données structurées circulent en JSON et les PDF en multipart. Le budget d’attente d’un import tient compte du transfert et du calcul des embeddings. Pour la recherche, le contrat impose le même modèle, la même révision et la même dimension qu’à l’indexation. Le périmètre transmis provient des autorisations vérifiées par la passerelle. [Contrats HTTP](../conception/api_contracts.md)

## 3.11 Gestion des pannes

Une recherche vide et une panne appellent deux réponses différentes. Dans le premier cas, l’étudiant peut reformuler sa question. Dans le second, il reçoit une erreur temporaire et son historique reste intact. Une sortie du LLM citant un passage absent est rejetée. Un retrait exclut immédiatement le guide des sélections SQL. Une purge Qdrant en échec est réessayée et les références sont revérifiées avant l’enregistrement du tour. Les budgets de temps et le cloisonnement des défaillances devront être vérifiés lors des essais d’intégration. [Analyse des pannes](../conception/failure_analysis.md)

## 3.12 Conclusion

La conception permet de suivre un PDF depuis son dépôt jusqu’à la citation d’une page dans la conversation. La revue du binôme devra confirmer les contrats et les choix de déploiement. La sélection du modèle d’embedding et du fournisseur LLM précédera les essais de pertinence et de performance.

# Feuille de route

Le 16 décembre, le frontend du binôme, le déploiement à sept conteneurs et la simulation de panne ont fait l’objet de la recette finale. La prochaine étape est la validation du binôme, la vidéo puis le rapport limité à vingt pages. [Bilan et mesures](STATUS.md) · [Scénario de démonstration](DEMO.md)

Les pourcentages délimitent les étapes prévues. L’avancement constaté est consigné dans [le suivi](STATUS.md).

| Plage | Étape | Critère de passage |
| --- | --- | --- |
| 0–10 % | Conception et architecture | Le binôme valide exigences, responsabilités, six diagrammes, contrats, données et analyse des pannes. |
| 10–20 % | Initialisation technique | Chacun des quatre services démarre indépendamment avec sa configuration. |
| 20–30 % | Ingestion Service | Un PDF échantillon produit des passages rattachés au document et aux pages. |
| 30–40 % | Embeddings et indexation | Les passages vectorisés et leur provenance sont retrouvés dans Qdrant. |
| 40–50 % | Retrieval Service | Une question retourne des passages pertinents et respecte la visibilité et le propriétaire pour PERSONAL. |
| 50–60 % | Generation Service | Le LLM produit une réponse vérifiable avec citations et son indisponibilité est traitée. |
| 60–70 % | API Gateway | La passerelle orchestre imports et questions selon le rôle et la visibilité. |
| 70–80 % | Frontend | Le parcours connexion commune, choix du corpus, question et consultation des sources fonctionne depuis l’interface. |
| 80–90 % | Déploiement, intégration et tests | La pile Compose fonctionne et les observations Pytest, Locust et pannes sont consignées. |
| 90–100 % | Rapport, présentation et démonstration | Le rapport et les supports reprennent les résultats mesurés et la démonstration est répétée. |

Le 15 décembre 2026, la mission 08.3 a vérifié le critère technique 60–70 % : chat HTTP authentifié, corpus PERSONAL et UNIVERSITY, génération Groq, citations ordonnées et historique privé transactionnel. Les 123 tests distincts réussissent. Le prochain jalon est la mission 09, frontend React, après validation du binôme. [Mesures du chat et bilan](STATUS.md#mission-083--chat-rag-et-conversations-privées)

Au 15 décembre 2026, les quatre services ont répondu à leur sonde et la mission 08.2.1 a vérifié le critère technique de l’étape 50–60 % auprès de Groq. Les réponses française et anglaise citent les pages attendues de PDF fictifs. Le hors-sujet, le contexte vide et la conservation des dix points existants ont été contrôlés. La revue du binôme précède le lancement de 08.3. [Recette distante et mesures](STATUS.md#mission-0821--recette-groq-sur-pdf-fictifs)

La mission 07.1 a vérifié les critères techniques des étapes 20–30 % et 30–40 % sur un import réel, avec réindexation, isolation et purge. [Résultats d’ingestion](STATUS.md#mission-071--validation-finale)

Au 14 décembre 2026, la mission 08.1 satisfait le critère technique de l’étape 40–50 % sur des PDF de démonstration. La recette authentifiée vérifie le classement, le document, la page et l’isolation PERSONAL. La prochaine étape à faire valider par le binôme est 08.2, génération et citations à partir des passages autorisés. Le jalon transversal de démarrage des quatre services reste ouvert. [Mesures et format du contexte](STATUS.md#mission-081--retrieval-service)

# Audit SEO et carte des dépendances

## Repérer et corriger un problème

Ouvrez `/audit` dans une session utilisateur avec `content:read`, `versions:read` et `translations:read`. L’analyse initiale continue après votre départ. Le rapport terminé reste disponible pendant la prochaine analyse. Attendez l’état prêt pour décider si vous pouvez supprimer une page sans risque.

1. Choisissez une langue et recherchez par titre ou adresse. Incluez les brouillons pour examiner les liens vers des fiches non publiées. Vérifiez séparément liens, métadonnées, titres et versions linguistiques absentes ou obsolètes. Le décompte porte sur les problèmes et peut dépasser le nombre de pages.
2. Ouvrez la source, corrigez l’original ou la traduction, enregistrez et revenez au rapport. Un changement d’adresse ou de visibilité peut nécessiter de vérifier les pages qui pointent vers celle-ci. Ajouter une cible auparavant absente peut réparer des liens existants.
3. Dans `/dependencies`, examinez les références entrantes, sortantes et les pages touchées indirectement. Vérifiez les versions privées avec un rédacteur habilité. Corrigez les liens des pages dépendantes avant suppression et contrôlez le résultat.

## API en arrière-plan

```http
GET /api/site-audit?background=true
GET /api/site-audit/status
GET /api/site-audit?background=true&group=links&page=1
GET /api/site-audit/impact/{content_id}?background=true
```

La première réponse de statut `202` indique la progression. Interrogez à intervalles croissants jusqu’à `ready` ou `failed`. Récupérez le rapport au changement de `generation`. En cas d’échec, consultez le journal du serveur et envoyez `refresh=true` une fois pour tout relancer. Interroger en demandant l’actualisation risque de relancer sans cesse des tâches coûteuses.

## Capacité et limites

Après le premier rapport, chaque processus API consulte le journal transactionnel toutes les cinq secondes. Modifier la configuration des langues, le domaine, le thème, le schéma, les formulaires ou les médias, ou traiter de très gros lots peut déclencher une analyse complète. Le cache propre à chaque processus se reconstruit après redémarrage. L’audit examine le contenu enregistré. Vérifiez séparément les codes HTTP réels, les URL canoniques et les liens externes.

Sur le jeu synthétique de 100 000 fiches en dix langues, une analyse complète a pris 234 secondes. Avec interrogation active, une modification est apparue dans le rapport en 457 à 548 ms. Le dernier test à 32 rédacteurs a traité 1 152 requêtes sans erreur, avec un p95 global de 2 932 ms. Utilisez `tests/load/large_catalog.py` et `tests/load/editor_scale.py` uniquement sur une base locale jetable préfixée par `mdhaps_scale_`. Ces mesures ne garantissent pas la latence en production.

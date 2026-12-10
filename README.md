# Prix des carburants

Comparateur des prix des carburants en France, en direct, dans un style de panneaux routiers.

- Prix de toutes les stations (gazole, E10, SP95, SP98, E85, GPL), recherche par ville, code postal ou autour de soi
- Coût d'un plein et économie par rapport à la moyenne du secteur
- Filtres (24h/24, lavage, boutique, gonflage, toilettes, autoroute)
- Favoris avec alerte de baisse de prix
- Carte de France par département, courbe d'évolution des prix
- Itinéraire vers la station avec Google Maps, Waze ou Plans
- Installable sur téléphone comme une application

## Données

- Prix en temps réel : [data.economie.gouv.fr](https://data.economie.gouv.fr/explore/dataset/prix-des-carburants-en-france-flux-instantane-v2/)
- Historique : archives annuelles officielles, transformées chaque jour en `historique.json` par la tâche GitHub Actions `historique.yml`

## Lancer sur son ordinateur

Double-cliquer sur `Lancer le site.bat` (Python requis). Le site s'ouvre sur http://localhost:8000.

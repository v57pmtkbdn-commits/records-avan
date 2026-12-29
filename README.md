# Records du club – AVAN Natation

Page web des records du club, mise à jour chaque lundi matin à partir des rankings publics de la FFN.

- `site/` : la page et les données (`records.json`)
- `scripts/maj.py` : lit la saison en cours et la précédente, puis remplace les records battus
- `.github/workflows/maj.yml` : lance le script chaque semaine et publie la page

Pour lancer une mise à jour tout de suite : onglet **Actions**, « Mise à jour des records », **Run workflow**.

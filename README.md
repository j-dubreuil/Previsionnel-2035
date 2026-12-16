# Bénéfice 2035 projeté

Estimation en cours d'année du bénéfice BNC (déclaration 2035, régime de la déclaration contrôlée) d'un professionnel libéral.

- Application statique en un fichier (`index.html`), sans serveur ni compte.
- Import de relevés bancaires PDF (Crédit Mutuel) ou CSV, classement automatique dans les rubriques de la 2035.
- Projection au 31 décembre, options Madelin / barème kilométrique, déductions médecin secteur 1, amortissements.
- Documents comptables : livre-journal des recettes et des dépenses, registre des immobilisations et des amortissements (export CSV, impression PDF, copie).
- Déclaration : montants à reporter case par case (2035, 2035-A, 2035-B, 2035-E, report 2042-C-PRO), avec comparaison N-1.
- Opérations hors compte bancaire (espèces, loyer, intérim…) saisies à la main, avec répétition mensuelle.
- Les données personnelles intégrées sont chiffrées (AES-GCM, clé dérivée PBKDF2) ; sans mot de passe, l'application s'ouvre vide.
- Les saisies et imports restent dans le navigateur (localStorage).

Lecture des PDF : [pdf.js](https://github.com/mozilla/pdf.js) (Apache 2.0, voir `pdfjs-LICENSE.txt`).

Outil d'estimation, ne remplace pas la déclaration établie avec l'expert-comptable ou l'AGA.

# Bénéfice 2035 projeté

Estimation en cours d'année du bénéfice BNC (déclaration 2035, régime de la déclaration contrôlée) d'un professionnel libéral.

- Application statique (`index.html` et pdf.js), sans serveur ni compte, sans aucune ressource externe.
- Import de relevés bancaires PDF (Crédit Mutuel) ou CSV, classement automatique dans les rubriques de la 2035.
- Opérations hors compte bancaire (espèces, loyer, intérim…) saisies à la main, avec répétition mensuelle.
- Projection au 31 décembre, options Madelin et barème kilométrique, déductions des médecins secteur 1.
- Registre des amortissements : plan linéaire (prorata au jour) ou dégressif (bascule en linéaire), par exercice.
- Documents : livre-journal des recettes et des dépenses, registre des immobilisations (CSV, impression, copie).
- Déclaration : montants à reporter case par case (2035, 2035-A, 2035-B, 2035-E, report 2042-C-PRO), avec comparaison N-1.

## Confidentialité

- Les données personnelles intégrées sont chiffrées (AES-GCM, clé dérivée par PBKDF2-SHA-256, 310 000 itérations).
  Sans mot de passe, l'application s'ouvre vide et reste utilisable avec ses propres imports.
- Le mot de passe n'est jamais enregistré. Avec « Se souvenir », seule une clé non exportable est conservée (IndexedDB).
- Une fois l'application déverrouillée, l'état (réglages, catégories, opérations importées) est enregistré chiffré.
- Sur une adresse `*.github.io`, partagée par tous les sites du même compte, aucune clé n'est conservée :
  préférer l'adresse Vercel ou un domaine dédié pour des données réelles.
- Une politique de sécurité du contenu interdit tout chargement externe.

## Structure

| Chemin | Rôle |
| --- | --- |
| `src/template.html` | page, styles et moteur (calcul, documents, déclaration) |
| `src/import.js` | lecture des relevés PDF et CSV, classement, déverrouillage |
| `build.py` | assemble `index.html` ; chiffre les données si elles sont fournies |
| `tests/test_app.py` | tests de bout en bout (Playwright) |
| `index.html` | fichier généré, publié par Vercel et GitHub Pages |
| `pdf.min.mjs`, `pdf.worker.min.mjs` | pdf.js 6.2.108 (Mozilla, Apache 2.0) |

## Construire

Les données (`data.json`) et le mot de passe restent hors du dépôt ; `build.py` refuse de les lire s'ils s'y trouvent.

```bash
python3 build.py                                    # version sans données
python3 build.py --data ~/prive/data.json --password-file ~/prive/.pw            # version publique chiffrée
python3 build.py --data ~/prive/data.json --password-file ~/prive/.pw --private-out ~/prive/build   # + version privée locale
```

Le chiffrement nécessite le paquet Python `cryptography`.

## Tester

```bash
pip install playwright && python3 -m playwright install chromium
python3 tests/test_app.py                           # tests génériques
BENEF_PW_FILE=~/prive/.pw python3 tests/test_app.py # + déverrouillage et stockage
```

## Avertissement

Outil d'estimation : il ne remplace pas la déclaration établie avec l'expert-comptable ou l'AGA.
Les paramètres fiscaux (barème kilométrique, taux) sont datés dans le code (`PARAMS`) et à mettre à jour chaque année.

Licence : voir `LICENSE` (tous droits réservés ; pdf.js sous Apache 2.0).

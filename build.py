#!/usr/bin/env python3
"""Assemble l'application à partir de src/.

Le dépôt ne contient aucune donnée personnelle : le fichier de données (JSON) et le mot de passe
sont lus hors du dépôt, et le script refuse de les lire s'ils s'y trouvent.

Exemples :
  # Version générique, sans données (index.html à la racine)
  python3 build.py

  # Version publique chiffrée + version privée en clair (pour un usage local uniquement)
  python3 build.py --data ~/prive/data.json --password-file ~/prive/.pw --private-out ~/prive/build

Le chiffrement reproduit exactement ce que la page sait déchiffrer : AES-GCM 256 bits,
clé dérivée du mot de passe par PBKDF2-SHA-256 (310 000 itérations), sel et vecteur aléatoires.
"""
import argparse
import base64
import json
import os
import re
import secrets
import shutil
import sys

RACINE = os.path.dirname(os.path.abspath(__file__))
FICHIERS_PDFJS = ['pdf.min.mjs', 'pdf.worker.min.mjs', 'pdfjs-LICENSE.txt']
ITERATIONS = 310_000


def dans_le_depot(chemin):
    """Vrai si le chemin pointe à l'intérieur du dépôt (où aucune donnée personnelle ne doit se trouver)."""
    chemin = os.path.realpath(chemin)
    return os.path.commonpath([chemin, RACINE]) == RACINE


def js(objet):
    """Sérialise en JSON insérable dans un <script> (la séquence </ fermerait la balise)."""
    return json.dumps(objet, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')


def assembler():
    """Insère src/import.js dans le modèle à l'emplacement /*IMPORT*/."""
    with open(os.path.join(RACINE, 'src', 'template.html'), encoding='utf-8') as f:
        modele = f.read()
    with open(os.path.join(RACINE, 'src', 'import.js'), encoding='utf-8') as f:
        module_import = f.read()
    if modele.count('/*IMPORT*/') != 1:
        sys.exit('Le modèle doit contenir exactement un emplacement /*IMPORT*/.')
    return modele.replace('/*IMPORT*/', module_import)


def sel_publie(dossier):
    """Sel du bloc chiffré déjà publié dans <dossier>/index.html, ou None.

    L'état enregistré par la page (réglages, imports) est chiffré avec une clé dérivée du mot de passe ET de ce sel :
    le conserver d'une publication à l'autre évite de rendre cet état illisible après chaque reconstruction."""
    try:
        with open(os.path.join(dossier, 'index.html'), encoding='utf-8') as f:
            m = re.search(r'const ENC=\{[^}]*"salt":"([A-Za-z0-9+/=]+)"', f.read())
        return base64.b64decode(m.group(1)) if m else None
    except (OSError, ValueError):
        return None


def chiffrer(donnees_json, mot_de_passe, sel=None):
    """Chiffre les données ; le résultat est lu par deriveKey() et openData() dans la page.

    Le sel peut être réutilisé (même mot de passe, même clé) ; le vecteur d'initialisation, lui, est toujours neuf."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    sel, iv = sel or secrets.token_bytes(16), secrets.token_bytes(12)
    cle = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=sel, iterations=ITERATIONS).derive(mot_de_passe.encode())
    # AESGCM.encrypt renvoie texte chiffré + étiquette, le format attendu par WebCrypto.
    texte_chiffre = AESGCM(cle).encrypt(iv, donnees_json.encode(), None)
    b64 = lambda octets: base64.b64encode(octets).decode()
    return {'it': ITERATIONS, 'salt': b64(sel), 'iv': b64(iv), 'ct': b64(texte_chiffre)}


def ecrire(dossier, html, avec_pdfjs):
    os.makedirs(dossier, exist_ok=True)
    with open(os.path.join(dossier, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(html)
    if avec_pdfjs:
        for nom in FICHIERS_PDFJS:
            shutil.copy(os.path.join(RACINE, nom), dossier)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--data', help='fichier JSON des données personnelles (hors du dépôt)')
    p.add_argument('--password-file', help='fichier contenant le mot de passe (hors du dépôt)')
    p.add_argument('--private-out', help='dossier de la version privée en clair (hors du dépôt)')
    p.add_argument('--out', default=RACINE, help='dossier de la version publique (par défaut : racine du dépôt)')
    a = p.parse_args()

    html = assembler()
    for nom in ('data', 'password_file', 'private_out'):
        chemin = getattr(a, nom)
        if chemin and dans_le_depot(chemin):
            sys.exit(f'Refusé : --{nom.replace("_", "-")} doit être hors du dépôt ({chemin}).')

    if not a.data:
        ecrire(a.out, html, avec_pdfjs=os.path.realpath(a.out) != RACINE)
        print('Version générique (sans données) écrite dans', a.out)
        return

    with open(a.data, encoding='utf-8') as f:
        donnees = f.read()
    json.loads(donnees)  # échoue tôt si le fichier n'est pas du JSON valide

    if a.password_file:
        with open(a.password_file, encoding='utf-8') as f:
            mot_de_passe = f.read().strip()
        if len(mot_de_passe) < 12:
            sys.exit('Mot de passe trop court (12 caractères minimum).')
        publique = html.replace('const ENC=/*ENC*/null;', 'const ENC=' + js(chiffrer(donnees, mot_de_passe, sel_publie(a.out))) + ';')
        ecrire(a.out, publique, avec_pdfjs=os.path.realpath(a.out) != RACINE)
        print('Version publique chiffrée écrite dans', a.out)

    if a.private_out:
        privee = html.replace('const PLAIN=/*PLAIN*/null;', 'const PLAIN=' + js(json.loads(donnees)) + ';')
        ecrire(a.private_out, privee, avec_pdfjs=True)
        print('Version privée en clair écrite dans', a.private_out, '(ne pas publier)')


if __name__ == '__main__':
    main()

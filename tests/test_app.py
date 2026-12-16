#!/usr/bin/env python3
"""Tests de bout en bout de la page publiée (index.html à la racine du dépôt).

Prérequis : Python 3, Playwright (pip install playwright) et un Chrome ou Chromium.
  python3 tests/test_app.py                       # tests génériques
  BENEF_PW_FILE=~/prive/.pw python3 tests/test_app.py   # ajoute les tests de déverrouillage

Variables : CHROME (chemin du navigateur, sinon Chromium de Playwright), BENEF_PW_FILE (mot de passe, hors dépôt).
Aucun test n'affiche ni n'écrit de donnée personnelle.
"""
import functools
import http.server
import os
import re
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

FICHIERS_STATIQUES = ['pdf.min.mjs', 'pdf.worker.min.mjs']
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV = os.path.join(RACINE, 'tests', 'fixtures', 'releve-test.csv')
echecs = []


def verifier(condition, message):
    print(('  ok   ' if condition else '  ÉCHEC ') + message)
    if not condition:
        echecs.append(message)


def serveur():
    class Silencieux(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    gestionnaire = functools.partial(Silencieux, directory=RACINE)
    srv = socketserver.TCPServer(('127.0.0.1', 0), gestionnaire)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_address[1]}/'


def nouvelle_page(nav, url, erreurs):
    page = nav.new_page(viewport={'width': 1280, 'height': 900}, accept_downloads=True)
    page.on('pageerror', lambda e: erreurs.append(str(e)))
    page.on('console', lambda m: erreurs.append(m.text) if m.type == 'error' else None)
    page.goto(url)
    page.wait_for_timeout(800)
    return page


def tests_generiques(nav, url):
    print('Chargement, sécurité de la page')
    erreurs = []
    page = nouvelle_page(nav, url, erreurs)
    verifier(page.title() != '', 'la page se charge')
    verifier(page.locator('meta[http-equiv="Content-Security-Policy"]').count() == 1, 'politique de sécurité du contenu présente')
    verifier('googleapis' not in page.content(), 'aucune police ni ressource externe')
    chiffree = page.evaluate('typeof ENC!=="undefined"&&ENC!==null')
    if chiffree:
        verifier(page.is_visible('#lock'), 'formulaire de déverrouillage visible')
        page.fill('#pw', 'mauvais-mot-de-passe')
        page.click('#lock button[type=submit]')
        page.wait_for_timeout(1500)
        verifier('incorrect' in page.inner_text('#pwmsg'), 'mauvais mot de passe refusé')

    print('Import CSV et classement')
    page.goto(url + '#estimation')
    page.fill('#date', '2025-12-31')
    page.goto(url + '#operations')
    page.set_input_files('#imp', CSV)
    page.wait_for_timeout(1500)
    journal = page.inner_text('#implog')
    verifier('8 opérations lues, 8 ajoutées' in journal, 'les 8 lignes du CSV sont importées')
    verifier('lignes de détail' in journal, 'avertissement sur les limites du CSV')
    page.set_input_files('#imp', CSV)
    page.wait_for_timeout(1200)
    verifier('0 ajoutées, 8 déjà présentes' in page.inner_text('#implog'), 'un second import ne crée pas de doublon')
    page.select_option('#fyear', '2025')
    lignes = page.evaluate("[...document.querySelectorAll('#optab tbody tr')].map(t=>t.innerText)")
    cat = lambda mot: next((l.split('\t')[-1] for l in lignes if mot in l), '')
    verifier(cat('CPAM') == 'Honoraires et recettes', 'CPAM classé en honoraires')
    verifier(cat('URSSAF') == 'Cotisations sociales personnelles obligatoires', 'URSSAF classé en cotisations')
    verifier(cat('FINANCES PUBLIQUES') == 'Exclu : personnel', 'prélèvement à la source exclu')
    verifier(cat('FORFAIT JANVIER') == 'Gains divers', 'forfait CPTS classé en gains divers')
    verifier(cat('VIR INCONNU') == 'Exclu : à vérifier', 'un crédit inconnu va en « à vérifier »')

    print('Reclassement par la liste déroulante')
    page.locator('#optab tbody tr', has_text='VIR INCONNU').locator('.catb').click()
    sel = page.locator('#optab select[data-op]')
    verifier(sel.count() == 1, 'la liste déroulante apparaît au clic')
    sel.select_option('gains')
    page.wait_for_timeout(300)
    verifier(page.locator('#opsBadge').inner_text() == '1', 'le compteur « à vérifier » se met à jour')

    print('Saisie manuelle')
    page.click('#presets button[data-preset=loyer]')
    page.fill('#mdate', '2025-01-31')
    page.fill('#mamt', '500')
    page.click('#manf button[type=submit]')
    page.wait_for_timeout(300)
    verifier('12 opérations ajoutées' in page.inner_text('#manmsg'), 'loyer répété sur 12 mois')

    print('Registre des amortissements (dégressif)')
    page.goto(url + '#amortissements')
    page.click('#addImmo')
    ligne = page.locator('#immos .row').last
    ligne.locator('[data-f=val]').fill('1623')
    ligne.locator('[data-f=date]').fill('2024-11-23')
    ligne.locator('[data-f=mode]').select_option('D')
    ligne.locator('[data-f=duree]').fill('3')
    page.wait_for_timeout(300)
    dotation = page.locator('#immos .row').last.locator('.pj').inner_text()
    verifier('755' in dotation, f'dotation dégressive 2025 = 755 € ({dotation.strip()})')

    print('Exports')
    page.goto(url + '#documents')
    page.wait_for_timeout(500)
    if page.is_visible('[data-dl=livre]'):
        with page.expect_download() as tel:
            page.click('[data-dl=livre]')
        contenu = open(tel.value.path(), encoding='utf-8-sig').read()
        verifier("'=1+1" in contenu, 'export CSV : formule neutralisée')
    page.goto(url + '#declaration')
    page.wait_for_timeout(600)
    verifier('écart d’arrondi' in page.inner_text('#declChk'), 'déclaration : contrôle du bénéfice affiché')

    print('Mobile')
    page.set_viewport_size({'width': 390, 'height': 844})
    for onglet in ('estimation', 'operations', 'documents', 'declaration'):
        page.goto(url + '#' + onglet)
        page.wait_for_timeout(300)
        verifier(page.evaluate('document.documentElement.scrollWidth') <= 390, f'pas de débordement horizontal ({onglet})')
    verifier(not erreurs, 'aucune erreur JavaScript ni violation de la politique de sécurité' + (f' : {erreurs[:3]}' if erreurs else ''))
    page.close()


def tests_deverrouillage(nav, url, mot_de_passe):
    print('Déverrouillage et stockage')
    erreurs = []
    page = nouvelle_page(nav, url, erreurs)
    page.fill('#pw', mot_de_passe)
    page.check('#pwr')
    page.click('#lock button[type=submit]')
    page.wait_for_timeout(3000)
    verifier(not page.is_visible('#lock'), 'déverrouillage réussi')
    page.wait_for_timeout(800)
    stockage = page.evaluate('JSON.stringify(Object.keys(localStorage))')
    verifier('benef2035-pw' not in stockage, 'aucun mot de passe dans le stockage')
    verifier('benef2035-v6e' in stockage and '"benef2035-v6"' not in stockage, 'état personnel enregistré chiffré uniquement')
    page.reload()
    page.wait_for_timeout(2500)
    verifier(not page.is_visible('#lock'), '« Se souvenir » : la clé est conservée sans mot de passe')
    page.click('#relock')
    page.wait_for_timeout(1500)
    verifier(page.is_visible('#lock'), 'le verrouillage efface la clé')
    verifier(not erreurs, 'aucune erreur JavaScript' + (f' : {erreurs[:3]}' if erreurs else ''))
    page.close()


def tests_reconstruction(nav):
    """Régression : après une reconstruction avec le même mot de passe, l'état enregistré doit rester lisible."""
    import json, shutil, subprocess, tempfile
    print('Reconstruction du bloc chiffré')
    with tempfile.TemporaryDirectory() as tmp:
        pub, donnees, pw = os.path.join(tmp, 'pub'), os.path.join(tmp, 'data.json'), os.path.join(tmp, 'pw')
        with open(donnees, 'w') as f:
            json.dump({'ops': [], 'ref': {}, 'defaults': {'km': {'cv': '5', 'elec': 'non', 'ytd': '1234', 'an': ''}}, 'ver': 1}, f)
        with open(pw, 'w') as f:
            f.write('mot-de-passe-de-test-123')
        def construire():
            subprocess.run([sys.executable, os.path.join(RACINE, 'build.py'), '--data', donnees, '--password-file', pw, '--out', pub],
                           check=True, capture_output=True)
        construire()
        for n in FICHIERS_STATIQUES:
            shutil.copy(os.path.join(RACINE, n), pub)
        class Silencieux(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        srv = socketserver.TCPServer(('127.0.0.1', 0), functools.partial(Silencieux, directory=pub))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{srv.server_address[1]}/'
        ctx = nav.new_context()
        page = ctx.new_page()
        page.goto(url)
        page.fill('#pw', 'mot-de-passe-de-test-123')
        page.click('#lock button[type=submit]')
        page.wait_for_timeout(2500)
        avant = page.evaluate("localStorage.getItem('benef2035-v6e')")
        verifier(avant is not None, 'état chiffré enregistré')
        salt1 = re.search(r'"salt":"([^"]+)"', open(os.path.join(pub, 'index.html')).read()).group(1)
        construire()
        salt2 = re.search(r'"salt":"([^"]+)"', open(os.path.join(pub, 'index.html')).read()).group(1)
        verifier(salt1 == salt2, 'le sel est conservé d\'une publication à l\'autre')
        page.reload()
        page.wait_for_timeout(1500)
        if page.is_visible('#lock'):
            page.fill('#pw', 'mot-de-passe-de-test-123')
            page.click('#lock button[type=submit]')
            page.wait_for_timeout(2500)
        verifier(not page.is_visible('#lock'), 'déverrouillage après reconstruction')
        verifier(page.evaluate("!document.querySelector('#stlost')"), "aucun avertissement d'état perdu")
        verifier(page.evaluate("localStorage.getItem('benef2035-v6e-old')") is None, "aucune mise de côté d'ancien état")
        # Mot de passe différent : l'ancien état est mis de côté et l'utilisateur est prévenu.
        avant = page.evaluate("localStorage.getItem('benef2035-v6e')")
        with open(pw, 'w') as f:
            f.write('un-autre-mot-de-passe-456')
        construire()
        page.evaluate("indexedDB.deleteDatabase('benef2035')")
        page.reload()
        page.wait_for_timeout(1500)
        page.fill('#pw', 'un-autre-mot-de-passe-456')
        page.click('#lock button[type=submit]')
        page.wait_for_timeout(2500)
        verifier(page.evaluate("!!document.querySelector('#stlost')"), "avertissement affiché quand l'état est illisible")
        verifier(page.evaluate("localStorage.getItem('benef2035-v6e-old')") == avant, "l'ancien état est conservé de côté")
        ctx.close()
        srv.shutdown()


def main():
    srv, url = serveur()
    try:
        with sync_playwright() as p:
            chrome = os.environ.get('CHROME')
            nav = p.chromium.launch(executable_path=chrome, args=['--no-sandbox']) if chrome else p.chromium.launch()
            tests_generiques(nav, url)  # chaque page a son propre contexte (stockage vierge)
            fichier = os.environ.get('BENEF_PW_FILE')
            if fichier:
                tests_deverrouillage(nav, url, open(os.path.expanduser(fichier)).read().strip())
            tests_reconstruction(nav)
            nav.close()
    finally:
        srv.shutdown()
    print(f'\n{len(echecs)} échec(s)' if echecs else '\nTous les tests passent.')
    sys.exit(1 if echecs else 0)


if __name__ == '__main__':
    main()

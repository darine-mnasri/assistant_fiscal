"""Vérifie les textes complets des articles à confirmer dans test_lot1."""
import json

passages = {}
with open('data/processed/code_irpp_is_2026.jsonl', encoding='utf-8') as f:
    for line in f:
        p = json.loads(line)
        passages[p['id']] = p

to_check = [
    ('code_irpp_is/2026/art51ter/1',    't01 - 15% irréguliers'),
    ('code_irpp_is/2026/art51quater/1', 't03 - taux 1%'),
    ('code_irpp_is/2026/art51sexies/1', 't04 - 20000 DT libératoire'),
    ('code_irpp_is/2026/art51bis/1',    't05 - 20% réduit à 10%'),
    ('code_irpp_is/2026/art58/1',       't06 - 15 jours'),
    ('code_irpp_is/2026/art55/1',       't07 - certificat de retenue'),
    ('code_irpp_is/2026/art7/1',        't08/t09 - installation/départ'),
    ('code_irpp_is/2026/art44quinquies/1', 't10 - cession fonds de commerce'),
    ('code_irpp_is/2026/art44quater/1', 't11 - libératoire TVA'),
    ('code_irpp_is/2026/art31/1',       't13 - seul associé'),
    ('code_irpp_is/2026/art56/1',       't14 - déclaration existence'),
    ('code_irpp_is/2026/art3/1',        't15 - non résidents'),
    ('code_irpp_is/2026/art44bis/2',    't16 - période forfaitaire'),
    ('code_irpp_is/2026/art54/1',       't21 - acomptes imputables'),
    ('code_irpp_is/2026/art54/3',       't21 - avance 15% non restituable'),
]

for pid, label in to_check:
    p = passages.get(pid)
    if p:
        print(f"\n[{pid}] ({label}) page={p['page_debut']}")
        print(p['texte'])
    else:
        print(f"\n[{pid}] INTROUVABLE")

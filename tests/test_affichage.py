from src.app import affichage as aff


def test_statuts():
    assert aff.statut_reponse({"information_trouvee": True, "reponse_complete": True, "reponse": "x"}) == "reponse"
    assert aff.statut_reponse({"information_trouvee": True, "reponse_complete": False, "reponse": "x"}) == "partielle"
    assert aff.statut_reponse({"information_trouvee": False, "reponse": "x"}) == "inconnu"
    assert aff.statut_reponse({"information_trouvee": None, "reponse": "x"}) == "inconnu"
    assert aff.statut_reponse({"information_trouvee": False, "reponse": "Je n'ai pas pu produire une réponse fiable."}) == "erreur"


def test_pages_et_sources():
    assert aff.libelle_pages([76, 77]) == "p. 76-77"
    assert aff.libelle_pages([78]) == "p. 78"
    assert aff.libelle_pages([]) == "page inconnue"
    s = [{"article": "40", "pages": [69, 70], "passage_id": "art40/1"},
         {"article": "40", "pages": [69, 70], "passage_id": "art40/2"},
         {"article": "5", "pages": [27], "passage_id": "art5/1"}]
    assert len(aff.sources_uniques(s)) == 2
    assert aff.libelle_source(s[0]) == "Article 40 (p. 69-70)"


def test_echapper_dollar():
    assert aff.echapper("5 $ et 6 $") == "5 \\$ et 6 \\$"


def test_extraits_cites():
    corpus = {"art40/1": {"texte": "A", "notes_bas_de_page": ["(1) n"]}, "art40/2": {"texte": "B", "notes_bas_de_page": []}}
    res = {"sources": [{"article": "40", "pages": [69], "passage_id": "art40/1, art40/2"}]}
    e = aff.extraits_cites(res, corpus)
    assert e[0]["texte"] == "A B" and e[0]["notes"] == ["(1) n"]
    assert aff.extraits_cites({"sources": [{"article": "9", "pages": [1], "passage_id": "art9/1"}]}, corpus) == []
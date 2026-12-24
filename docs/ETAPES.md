# Journal d'avancement - Assistant Fiscal Tunisien

**État actuel** : Steps 1 à 3 terminées (retrieval, génération, NLI). Jeu de test en cours de constitution : 75 questions vérifiées (lot dev + lot1 + lot2). Lot 2 non encore évalué. Prochaine action : lancer `evaluer_generation.py` sur le lot 2.

## Liste des étapes

### FAIT

- Step 1.1 : Indexation Qdrant avec BGE-M3
- Step 1.2 : Recherche hybride BM25 + vecteurs, fusion RRF
- Step 1.3 : Questions de développement (30 questions) et baseline retrieval
- Step 1.4 : Reranker bge-reranker-v2-m3
- Step 2 : Génération avec Groq
- Step 3 : Vérification NLI (mDeBERTa) et abstention
- Step 5 (partiel) : Jeu de test final — lot 1 (30 questions, évalué) et lot 2 (30 questions, créé, non évalué)

### À FAIRE

- Step 5 (suite) : Évaluer lot 2, créer lot 3, lancer évaluation finale complète
- Step 4 : Corrections corpus (D3b) + réindexation
- Step 6 : Interface Streamlit
- Step 7 : Vitesse du reranker

---

## Détail des étapes terminées

### Step 1.1 : Indexation Qdrant avec BGE-M3

1. **Corpus** : `data/processed/code_irpp_is_2026.jsonl` — 240 passages, Code IRPP/IS 2026
2. **Embedder** : `src/retrieval/embedder.py` — BAAI/bge-m3, 1024 dim
3. **Indexeur** : `src/retrieval/indexer.py` — stockage local `./qdrant_data/`, UUID déterministe via MD5 (Qdrant rejette les string IDs), protection anti-doublons par hash
4. **Scripts** : `index_corpus.py`, `clean_reindex.py`, `check_index_status.py`

**Vérification** :
```bash
python scripts/check_index_status.py   # Points indexés: 240
```

**Décisions** :
- Qdrant local (Docker non disponible)
- UUID déterministe : `hashlib.md5(passage_id).hexdigest()` → UUID
- `skip_existing=True` par défaut : relancer l'indexation ne crée pas de doublons

---

### Step 1.3 : Questions de développement et baseline retrieval

**Fichiers** :
- `data/evaluation/dev_questions.jsonl` : 15 questions, `verifie: true`
- `data/evaluation/dev_questions_2.jsonl` : 15 questions, `verifie: true`

**Scripts** :
- `scripts/evaluer_retrieval.py` : Recall@1/3/5/10 et MRR, niveaux article et passage
- `scripts/marquer_verifie.py` : marque `verifie: true` sur n'importe quel fichier JSONL (`--fichier`)

**Baseline vectorielle** (top_k=10) :
- Article : Recall@1 = 0.87 / Recall@5 = 0.97 / MRR = 0.903
- Passage : Recall@1 = 0.80 / Recall@5 = 0.93 / MRR = 0.862

**Règle** : un changement de la recherche n'est conservé que si `evaluer_retrieval.py` l'améliore sans dégrader les autres questions.

---

### Step 1.2 : Recherche hybride BM25 + vecteurs (RRF)

**Fichier** : `src/retrieval/langchain_retriever.py`

Index BM25 construit au premier appel depuis les passages Qdrant (corpus = chemin + texte). Tokenisation : minuscules, sans accents, sans mots vides (~50 mots), dépluralisation naïve. Fusion RRF k=60 sur 30 candidats par méthode. Exception : si la question cite "article N", filtre Qdrant sur ce champ uniquement, pas de BM25.

---

### Step 1.4 : Reranker bge-reranker-v2-m3

**Fichier** : `src/retrieval/langchain_retriever.py`

CrossEncoder `BAAI/bge-reranker-v2-m3`, max_length=512, batch_size=8, chargement lazy. Paires : `(question, chemin\ntexte)`. Non appliqué quand la question cite un article (recherche filtrée).

**Options `evaluer_retrieval.py`** :
```bash
python scripts/evaluer_retrieval.py                          # hybride + reranker (défaut)
python scripts/evaluer_retrieval.py --sans-reranker          # hybride seul
python scripts/evaluer_retrieval.py --vecteur --sans-reranker  # vecteurs seuls
python scripts/evaluer_retrieval.py --limite 5               # test rapide
```

**Résultats comparatifs (30 questions dev)** :

| Configuration      | Art. R@1 | Art. R@5 | Art. MRR | Pass. MRR |
|--------------------|----------|----------|----------|-----------|
| Vecteurs seuls     | 0.87     | 0.97     | 0.903    | 0.862     |
| Hybride (RRF)      | 0.83     | 0.97     | 0.900    | 0.742     |
| Hybride + reranker | 0.90     | 1.00     | 0.944    | 0.796     |

**Configuration retenue** : hybride + reranker.

---

### Step 2 : Génération avec Groq

**Fichiers** :
- `src/generation/generateur.py` : module complet
- `scripts/tester_generation.py` : test manuel sur quelques questions
- `scripts/evaluer_generation.py` : évaluation systématique (abstention + couverture)

**Architecture** :
- Retriever → passages (top_k=5 après reranking)
- Si la question cite un article : tous les passages de cet article fournis au LLM (expansion)
- Si la question cite un paragraphe ("paragraphe III de l'article 52") : filtrage sur ce paragraphe
- Voisinage : passages précédent et suivant ajoutés pour les 3 premiers articles du résultat
- Contexte : passages regroupés par article, amorces de rappel retirées, limite 13 000 caractères
- Sortie JSON : `information_trouvee`, `reponse_complete`, `reponse`, `extraits_utilises`
- Modèle : `openai/gpt-oss-120b` via Groq, température 0, max 1200 tokens (config `config/models.yaml`)
- Gestion débit : budget TPM 7 000 tokens/min, retry automatique sur rate_limit avec délai Groq

**Résultats sur 45 questions (30 dev + 15 sans réponse)** :
- Abstention : 15/15 = 1.00 (jamais de réponse inventée hors corpus)
- Couverture : 30/30 = 1.00 (toujours une réponse quand l'info existe)
- Réponses partielles : 0

**Cas limite identifié** : u08 ("contester un redressement fiscal") — dans une version antérieure (`resultats_generation_v1.jsonl`), le système avait répondu avec art.44 sexies (retrait du forfaitaire, qui cite un tribunal). Corrigé dans la version courante (`resultats_generation.jsonl`) : abstention correcte.

**Fichiers de résultats** :
- `data/evaluation/resultats_generation.jsonl` : version courante, 45 questions (dev + u)
- `data/evaluation/resultats_generation_v2.jsonl` : version antérieure, même périmètre

---

### Step 3 : Vérification NLI et abstention

**Fichiers** :
- `src/verification/nli.py` : module complet
- `scripts/verifier_nli.py` : vérifie les réponses produites par le générateur
- `scripts/tester_nli_perturbations.py` : calibration sur phrases vraies/fausses
- `data/evaluation/nli_perturbations.jsonl` : 14 items de calibration (art. 6, 40, 44, 44 ter, 52, 60)
- `data/evaluation/verification_nli.jsonl` : résultats NLI sur les 30 questions dev

**Architecture NLI** :
- Modèle : `MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7`
- Réponse découpée en faits simples (`decouper_phrases` + `atomiser`)
- Fenêtres glissantes sur les passages sources (170 mots, pas 110)
- Sélection des 6 fenêtres les plus pertinentes par fait (recouvrement de mots + nombres)
- Statuts : `soutenu` (p_entail ≥ seuil), `contredit` (p_contra > seuil), `non confirmé`
- Contrôle déterministe des nombres : chiffre cité dans la réponse absent des passages → alerte
- Niveaux de sortie : OK / A VERIFIER / CONTREDIT

**Résultats NLI sur 30 questions dev** (seuils 0.5/0.5) :
- OK : majorité des questions
- CONTREDIT (faux positifs NLI connus) : dev09, dev12, h08, h13 — réponses correctes mais NLI peine sur les longs articles découpés en fenêtres
- A VERIFIER : dev03, dev05, dev10, dev14, dev15 — phrases méta ou abrogations non confirmables par NLI

Le NLI est utilisé comme signal d'alerte, pas comme juge final.

**Options `verifier_nli.py`** :
```bash
python scripts/verifier_nli.py                              # toutes les réponses
python scripts/verifier_nli.py --ids h11 h14 dev07          # quelques questions
python scripts/verifier_nli.py --seuil-entail 0.6 --seuil-contra 0.4
```

---

### Step 5 (partiel) : Jeu de test final

**Fichiers** :
- `data/evaluation/test_lot1.jsonl` : 30 questions, lot 1, `verifie: true`
- `data/evaluation/test_lot2.jsonl` : 30 questions, lot 2, `verifie: true`

**test_lot1.jsonl** — Articles couverts : 3, 7, 31, 38, 44 bis, 44 quater, 44 quinquies, 47, 48 ter, 50, 51 bis, 51 ter, 51 quater, 51 sexies, 51 septies, 54, 55, 56, 57, 58. 9 questions sans réponse (hors domaine, hors corpus, zone grise).

**Résultats sur test_lot1.jsonl** :
- Abstention : 9/9 = 1.00
- Couverture : 21/21 = 1.00
- Réponses partielles : 0

**test_lot2.jsonl** — Articles couverts : 1, 6, 14, 32, 40, 41, 44, 44 ter, 44 sexies, 49, 57, 59 ter, 60, 62. 9 questions sans réponse (autre édition, article inexistant, hors domaine, hors corpus, zone grise). Non encore évalué.

**Nouvelles catégories** dans le lot 2 :
- `sans_reponse_autre_edition` : questions sur une édition 2025 ou 2027 du code
- `sans_reponse_fausse_premisse` : questions citant un article inexistant (art.90, art.44 septies)

**Script utilitaire** : `scripts/lire_pages_pdf.py` — lit des pages directement depuis le PDF avec PyMuPDF sans passer par le JSONL.

---

## Décisions globales du projet

### Modèles

- Embeddings : BAAI/bge-m3 (1024 dim, multilingue)
- Reranker : BAAI/bge-reranker-v2-m3
- LLM : Groq — `openai/gpt-oss-120b`, température 0
- NLI : MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7

### Pipeline complet

Retrieval hybride (BGE-M3 + BM25, RRF k=60, 30 candidats) → Reranking (bge-reranker, top 5) → Expansion voisinage + article entier si cité → Génération (Groq, JSON structuré) → Vérification NLI → Abstention si `information_trouvee: false`

### Format corpus

```json
{
  "id": "code_irpp_is/2026/art1/1",
  "document_id": "code_irpp_is",
  "edition": "2026",
  "article": "1",
  "passage": 1,
  "texte": "...",
  "texte_indexe": "Article 1\n...",
  "page_debut": 25,
  "hash": "b25da618c43d62b4...",
  "chemin": "Chapitre I > Section I > Article 1"
}
```

### Multi-documents

Architecture supporte plusieurs éditions (via `edition`) et plusieurs codes (via `document_id`). Filtrage Qdrant par metadata disponible.

---

## Problèmes connus non résolus

- Vitesse reranker : ~50 s/question sur CPU. À traiter avant la démo (réduire `n_candidats` ou GPU).
- h10 : reranker classe art.51 sexies avant art.52. Erreur réelle non corrigée.
- NLI faux positifs sur longs articles découpés (dev09, dev12, h08, h13).
- FutureWarning HuggingFace : `get_sentence_embedding_dimension` deprecated. Non bloquant.
- Exception `msvcrt` à la fermeture de QdrantClient sur Windows. Non bloquant.
- FutureWarning PyMuPDF : `import fitz` deprecated, utiliser `import pymupdf`. Non bloquant.

---

## Prochaine action

```bash
python scripts/evaluer_generation.py --fichier data/evaluation/test_lot2.jsonl
```

Ensuite : créer le lot 3 (articles non encore couverts : 4, 8–13, 15–26, 28–30, 33–37, 39, 42, 43, 45, 46, 48 bis–nonies, 49 bis–nonies, 51, 53, 57, 63–78) pour atteindre 150–200 questions totales, puis lancer l'évaluation finale complète.

# Journal d'avancement - Assistant Fiscal Tunisien

**État actuel** : Retrieval complet (vecteurs + BM25 + reranker). Hybride + reranker retenu : article Recall@5 = 1.00, MRR = 0.944. Prêt pour la génération (Groq).

## Liste des étapes

### FAIT

**Step 1.1 : Indexation Qdrant avec BGE-M3**

**Step 1.3 : Questions de développement (30 questions) et baseline**

**Step 1.2 : Recherche hybride BM25 + vecteurs, fusion RRF**

**Step 1.4 : Reranker bge-reranker-v2-m3**

### À FAIRE

**Step 2 : Génération avec Groq**

**Step 3 : Vérification NLI (mDeBERTa) et abstention**

**Step 4 : Corrections corpus (D3b) + réindexation**

**Step 5 : Jeu d'évaluation final (150-200 questions)**

**Step 6 : Interface Streamlit**

**Step 7 : Vitesse du reranker**

---

## Détail des étapes terminées

### Step 1.1 : Indexation Qdrant avec BGE-M3

**Ce qui a été fait** :

1. **Parsing** : Code IRPP/IS 2026 parsé en 240 passages structurés
   - Fichier : `data/processed/code_irpp_is_2026.jsonl`
   - Chaque passage : id, article, texte, metadata (chapitre, section, page, etc.)

2. **Embedder** : `src/retrieval/embedder.py`
   - Modèle : BAAI/bge-m3 (1024 dimensions, multilingue)
   - Tests : `tests/test_embedder.py`

3. **Indexeur Qdrant** : `src/retrieval/indexer.py`
   - Stockage local `./qdrant_data/` (2.3 MB, 240 points)
   - UUID déterministe : `hashlib.md5(passage_id).hexdigest()` → UUID (Qdrant rejette les string IDs)
   - Protection anti-doublons : vérification par hash + upsert par UUID déterministe
   - Tests : `tests/test_indexer.py`

4. **Scripts** :
   - `scripts/index_corpus.py` : options `--clear`, `--batch-size`
   - `scripts/clean_reindex.py` : suppression + ré-indexation propre
   - `scripts/check_index_status.py` : vérification rapide

**Vérification** :
```bash
python scripts/check_index_status.py   # Points indexés: 240
```

**Décisions** :
- Qdrant local (Docker non disponible), migration server possible plus tard
- UUID déterministe : Qdrant rejette les string IDs
- Protection anti-doublons : `skip_existing=True` par défaut

---

### Step 1.3 : Questions de développement et baseline

**Fichiers** :
- `data/evaluation/dev_questions.jsonl` : 15 questions, `verifie: true`
- `data/evaluation/dev_questions_2.jsonl` : 15 questions, `verifie: true` (vérifiées manuellement)

**Types de questions couverts** : direct, chiffre, reformulé, abrogé, date, tableau, oui/non, multi-articles (`tous_requis: true`), article explicite

**Articles couverts** : 1, 2, 5, 6, 27, 40, 41, 44, 44 ter, 44 sexies, 48, 49, 52, 59 ter, 60, 61, 62

**Scripts** :
- `scripts/evaluer_retrieval.py` : Recall@1/3/5/10 et MRR, niveaux article et passage
- `scripts/marquer_verifie.py` : marquer `verifie: true` sur les questions

**Baseline vectorielle** (top_k=10, filtre article activé sur questions citant un article) :
- Article : Recall@1 = 0.87 / Recall@5 = 0.97 / MRR = 0.903
- Passage : Recall@1 = 0.80 / Recall@5 = 0.93 / MRR = 0.862

**Cas faibles identifiés** :
- dev04 (art.6, diplomates) : rang 4 — mots clés trop génériques
- dev06 (art.41, IR non déductible) : rang 3 — question reformulée
- h12 (art.49 + art.60, `tous_requis: true`) : RATÉ — top-10 ne remonte pas art.60

**Règle** : un changement de la recherche n'est conservé que si `python scripts/evaluer_retrieval.py` l'améliore sans dégrader les autres questions.

---

### Step 1.2 : Recherche hybride BM25 + vecteurs (RRF)

**Fichier modifié** : `src/retrieval/langchain_retriever.py`

**Ce qui a été ajouté** :

Index BM25 construit au premier appel à `invoke()` à partir des passages de Qdrant. Corpus = `chemin + texte` de chaque passage. Tokenisation : minuscules, suppression des accents (NFD), suppression des mots vides (liste fixe ~50 mots), dépluralisation naïve (retrait du `s` final sur mots > 3 caractères).

Fusion par Reciprocal Rank Fusion (k=60) : chaque méthode (vecteurs, BM25) produit 30 candidats (`n_candidats=30`), RRF calcule `1/(60+rang)` pour chaque passage dans chaque liste, les scores sont sommés, les 30 meilleurs passent à l'étape suivante.

Exception : si la question cite explicitement "article N", filtre Qdrant sur ce champ, pas de BM25, pas de RRF.

**Résultats hybride seul** (sans reranker) :
- Article : Recall@1 = 0.83 / Recall@5 = 0.97 / MRR = 0.900
- Passage : MRR = 0.742
- Corrige h12 (tous_requis) et dev06 par rapport à la baseline vectorielle
- Dégrade dev04 et le niveau passage par rapport à la baseline vectorielle

---

### Step 1.4 : Reranker bge-reranker-v2-m3

**Fichier modifié** : `src/retrieval/langchain_retriever.py`

**Ce qui a été ajouté** :

Les 30 candidats RRF sont reclassés par un cross-encoder (`sentence_transformers.CrossEncoder`, modèle `BAAI/bge-reranker-v2-m3`, `max_length=512`). Paires soumises au cross-encoder : `(question, chemin\ntexte)`. Batch size 8. Le reranker est chargé au premier appel (lazy loading). Les `top_k` meilleurs sont renvoyés.

Le reranker n'est pas appliqué quand la question cite "article N" (recherche filtrée, les résultats sont déjà ciblés).

**Options du script `evaluer_retrieval.py`** :
```bash
python scripts/evaluer_retrieval.py                        # hybride + reranker (défaut)
python scripts/evaluer_retrieval.py --sans-reranker        # hybride seul
python scripts/evaluer_retrieval.py --vecteur --sans-reranker  # vecteurs seuls
python scripts/evaluer_retrieval.py --limite 5             # test rapide, 5 questions
```

**Résultats comparatifs (30 questions)** :

| Configuration         | Art. R@1 | Art. R@5 | Art. MRR | Pass. MRR |
|-----------------------|----------|----------|----------|-----------|
| Vecteurs seuls        | 0.87     | 0.97     | 0.903    | 0.862     |
| Hybride (RRF)         | 0.83     | 0.97     | 0.900    | 0.742     |
| Hybride + reranker    | 0.90     | 1.00     | 0.944    | 0.796     |

**Configuration retenue** : hybride + reranker.

**Points ouverts** :

- Vitesse : ~50 secondes par question sur CPU (1494 s pour 30 questions). Pistes : réduire `n_candidats` de 30 à 15, ou utiliser un GPU.
- h10 : le reranker classe art.51 sexies avant art.52 (erreur de classement réelle).
- Questions citant un article (h13, h14) : le bon passage n'est pas toujours en tête. À traiter par expansion parent-enfant (fournir au générateur tous les passages de l'article cité).
- Les 30 questions de dev sont saturées au niveau article (Recall@3 = 1.00 en hybride + reranker) : ne plus régler la recherche sur ce jeu. Le test final portera sur 150-200 questions dont ~30% sans réponse dans le code.

---

## Décisions globales du projet

### Modèles choisis

- **Embeddings** : BAAI/bge-m3 — multilingue, 1024 dim
- **Reranker** : BAAI/bge-reranker-v2-m3 — cross-encoder, même famille
- **LLM** : Groq (openai/gpt-oss-120b) — faible latence, bon français
- **NLI** : MoritzLaurer/mDeBERTa-v3-base-mnli-xnli

### Architecture RAG

Pipeline : Retrieval hybride (BGE-M3 + BM25, RRF) → Reranking (bge-reranker) → Génération (Groq) → Vérification NLI → Abstention si confiance insuffisante

Seuils à calibrer (Step 3) : NLI entailment min 0.75, contradiction max 0.15

### Format données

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

L'architecture supporte plusieurs éditions (via `edition`) et plusieurs codes (via `document_id`). Filtrage Qdrant par metadata disponible.

---

## Problèmes connus non résolus

- Vitesse reranker : ~50 s/question sur CPU. Non bloquant pour le dev, à traiter avant la démo.
- h10 : art.51 sexies classé avant art.52 par le reranker. Erreur réelle, non corrigée.
- Questions citant un article explicite : bon passage pas toujours en tête. Traitement prévu par expansion parent-enfant au moment de la génération.
- FutureWarning HuggingFace : `get_sentence_embedding_dimension` deprecated. Non bloquant.
- Exception `msvcrt` à la fermeture de QdrantClient sur Windows. Non bloquant.

---

## Prochaine étape : Step 2 — Génération avec Groq

**À faire** :
- Prompt avec les passages retenus par le retriever (top_k=5 après reranking)
- Expansion parent-enfant quand la question cite un article : fournir tous les passages de cet article au LLM
- Réponse avec citation de l'article et de la page
- Modèle : Groq (openai/gpt-oss-120b)

**Critère de succès** : réponses correctes sur dev_questions.jsonl, citations d'articles exactes, pas de réponse inventée (hallucination).

# Journal d'avancement - Assistant Fiscal Tunisien

**État actuel** : Baseline retrieval vectoriel mesurée sur 30 questions. Recall@5 article = 0.97, MRR article = 0.903. Prêt pour Step 1.2 (hybrid search).

## Liste des étapes

### FAIT

**Step 1.1 : Indexation Qdrant avec BGE-M3**

**Step 1.3 (partiel) : Questions de développement créées et vérifiées**
- 30 questions réparties en deux fichiers
- Infrastructure d'évaluation (evaluer_retrieval.py) en place
- Baseline mesurée

### À FAIRE

**Step 1.2 : Recherche hybride (BM25 + vector) + reranking**

**Step 2 : Génération avec Groq**

**Step 3 : NLI verification avec mDeBERTa**

**Step 4 : Mécanisme d'abstention**

**Step 5 : Interface utilisateur**

**Step 6 : Évaluation finale (180 questions test)**

---

## Détail des étapes terminées

### Step 1.1 : Indexation Qdrant avec BGE-M3

**Ce qui a été fait** :

1. **Parsing** : Code IRPP/IS 2026 déjà parsé en 240 passages structurés
   - Fichier : `data/processed/code_irpp_is_2026.jsonl`
   - Chaque passage contient : id, article, texte, metadata (chapitre, section, page, etc.)

2. **Embedder** : Wrapper pour BGE-M3
   - Fichier : `src/retrieval/embedder.py`
   - Modèle : BAAI/bge-m3 (1024 dimensions, multilingue)
   - Supporte batch encoding pour performance
   - Tests : `tests/test_embedder.py` (tous passent)

3. **Indexeur Qdrant** : Indexation avec protection anti-doublons
   - Fichier : `src/retrieval/indexer.py`
   - Stockage : local dans `./qdrant_data/` (2.3 MB pour 240 points)
   - UUID déterministe : conversion `passage_id` → UUID via MD5 hash
     - Exemple : `"code_irpp_is/2026/art1/1"` → `"7af2bd2c-1c05-32a1-8d25-5e3d762928fa"`
     - Raison : Qdrant rejette les string IDs, accepte seulement UUID ou integer
   - Protection anti-doublons double :
     - Vérification par hash avant indexation (`skip_existing=True` par défaut)
     - UUID déterministe permet upsert automatique
   - Tests : `tests/test_indexer.py`

4. **Retriever LangChain** : `src/retrieval/langchain_retriever.py`
   - Classe `QdrantLangChainRetriever` hérite de `BaseRetriever`
   - Méthodes : `invoke()` (LangChain 0.2+) et `_get_relevant_documents()`
   - Déduplication côté retriever par passage ID
   - Factory : `create_retriever()`
   - Ajout d'un filtre Qdrant sur le champ `article` quand la question cite explicitement un article
     - Fonction `extraire_article(question)` : regex sur "article X", "article X bis/ter/..."
     - Si la question cite "article 44 ter" → filtre `article == "44 ter"` avant la recherche vectorielle
     - Si l'article cité est absent de l'index (ex. abrogé et absent) : fallback sans filtre

5. **Scripts** :
   - `scripts/index_corpus.py` : Indexation avec options `--clear`, `--batch-size`
   - `scripts/clean_reindex.py` : Suppression + ré-indexation propre
   - `scripts/test_retriever.py` : Test avec 3 questions (validé)
   - `scripts/check_index_status.py` : Vérification rapide nombre de points

**Vérification** :
```bash
python scripts/check_index_status.py   # Sortie attendue : Points indexés: 240
python scripts/test_retriever.py       # 5 résultats pertinents, scores 0.4-0.7
```

**Décisions techniques** :

- **Qdrant local** : Docker non disponible, mode `path="./qdrant_data"` suffisant pour dev
- **UUID déterministe** : Qdrant rejette les string IDs ; `hashlib.md5(passage_id).hexdigest()` converti en UUID permet upsert automatique
- **Filtre article** : Si la question cite explicitement un article, filtrer sur ce champ avant la recherche vectorielle améliore la précision pour les questions directes (type "Que dit l'article X ?")

**Problèmes résolus** :
- 512 points au lieu de 240 : cause = relances multiples sans clear → solution : `skip_existing=True` + UUID déterministe
- String ID invalide pour Qdrant → UUID via MD5
- `get_relevant_documents()` absent en LangChain 0.2+ → deux méthodes (`invoke` + `_get_relevant_documents`) appelant `_search()`

**Métriques** :
- 240 passages indexés
- Dimension : 1024
- Taille index : 2.3 MB
- Temps indexation : ~18 min sur CPU

---

### Step 1.3 (partiel) : Questions de développement

**Ce qui a été fait** :

1. **Fichier 1** : `data/evaluation/dev_questions.jsonl` — 15 questions, toutes marquées `verifie: true`
2. **Fichier 2** : `data/evaluation/dev_questions_2.jsonl` — 15 questions, toutes marquées `verifie: false`
3. **Script d'évaluation** : `scripts/evaluer_retrieval.py`
4. **Script de marquage** : `scripts/marquer_verifie.py`

**Format des questions** :
```json
{
  "id": "dev01",
  "question": "Qui doit payer l'impôt sur le revenu ?",
  "articles_attendus": ["1", "2"],
  "passages_attendus": ["code_irpp_is/2026/art1/1"],  // optionnel
  "type": "direct",
  "statut_attendu": "en_vigueur",
  "reponse_attendue": "toute personne physique...",
  "tous_requis": false,   // si true : tous les articles_attendus doivent apparaître
  "verifie": true
}
```

**Types de questions couverts** :
- `direct` : définition (qu'est-ce que X ?)
- `chiffre` : taux, montant, nombre de jours
- `reformule` : question indirecte qui ne cite pas l'article
- `abroge` : article abrogé (dev15, art.61)
- `date` : délai de déclaration
- `tableau` : barème (tranche de revenu)
- `oui_non` : question binaire
- `multi_articles` : réponse nécessite deux articles (h12 : IS + délai déclaration, `tous_requis: true`)
- `article_explicite` : la question cite directement l'article (h13, h14)

**Articles couverts par les 30 questions** :
dev_questions.jsonl : art. 1, 2, 5, 6, 27, 40, 41, 44 ter, 44 sexies, 49, 52, 59 ter, 60, 61, 62
dev_questions_2.jsonl : art. 44, 48, 49, 52, 60

**Script evaluer_retrieval.py** :
- Accepte un ou plusieurs fichiers JSONL en argument ; par défaut charge les deux fichiers
- Lance le retriever avec `top_k=10`
- Mesure Recall@1, @3, @5, @10 et MRR au niveau article
- Mesure Recall@1, @3, @5, @10 et MRR au niveau passage si `passages_attendus` est présent
- Affiche un tableau ligne par ligne (id, rang article, rang passage, attendu, top-5 renvoyés)
- `tous_requis: true` → le rang est celui du dernier article requis à apparaître

**Script marquer_verifie.py** :
- `python scripts/marquer_verifie.py dev01 dev02 ...` : met `verifie: true` sur ces IDs dans dev_questions.jsonl
- `python scripts/marquer_verifie.py --liste` : affiche l'état de vérification de chaque question

**Vérification** (à lancer) :
```bash
python scripts/evaluer_retrieval.py
# Affiche Recall@1/3/5/10 et MRR niveau article et passage pour les 30 questions
```

**Ce qui reste à faire pour Step 1.3** :
- Marquer les 15 questions de dev_questions_2.jsonl comme vérifiées si les réponses sont correctes

**Baseline mesurée (retrieval vectoriel pur, top_k=10, filtre article activé)** :

Niveau article (30 questions) :
- Recall@1 = 0.87
- Recall@3 = 0.93
- Recall@5 = 0.97
- Recall@10 = 0.97
- MRR = 0.903

Niveau passage (15 questions avec passages_attendus) :
- Recall@1 = 0.80
- Recall@3 = 0.93
- Recall@5 = 0.93
- Recall@10 = 1.00
- MRR = 0.862

Cas ratés :
- dev04 (art.6, diplomates) : rang 4 au lieu de 1 — art.2, 59, 52 remontés avant art.6
- dev06 (art.41, IR non déductible) : rang 3 — art.39quater et art.39 remontés avant
- h12 (art.49 + art.60, tous_requis=true) : RATÉ — top-10 ne contient pas art.60 (top 5 = 49,49,49,49,52)

---

## Décisions globales du projet

### Modèles choisis

- **Embeddings** : BAAI/bge-m3 — multilingue, 1024 dim
- **Reranker** : BAAI/bge-reranker-v2-m3
- **LLM** : Groq (llama-3.3-70b) — faible latence, bon français
- **NLI** : MoritzLaurer/mDeBERTa-v3-base-mnli-xnli

### Architecture RAG

Pipeline : Retrieval hybride (BGE-M3 + BM25) → Reranking (bge-reranker) → Génération (Groq) → Vérification NLI → Abstention si confiance insuffisante

Seuils à calibrer (Step 4) : retrieval score min 0.4, NLI entailment min 0.75, contradiction max 0.15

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

L'architecture supporte plusieurs éditions (via `edition`) et plusieurs codes (via `document_id`). Filtrage Qdrant par metadata.

---

## Problèmes connus non résolus

- Performance CPU : indexation lente (~18 min pour 240 passages). Non bloquant pour dev.
- FutureWarning HuggingFace : `get_sentence_embedding_dimension` deprecated. Non bloquant.
- Exception `msvcrt` à la fermeture de QdrantClient sur Windows (portalocker). Non bloquant.
- Les 15 questions de dev_questions_2.jsonl ne sont pas encore vérifiées manuellement (`verifie: false`).

---

## Prochaine étape : Step 1.2 — Recherche hybride + reranking

**Contexte** : la baseline vectorielle est déjà très haute (Recall@5 = 0.97, MRR = 0.903). Le hybrid search doit au moins maintenir ces chiffres et améliorer les cas faibles : dev04, dev06, h12.

**À faire** :
- `src/retrieval/bm25_retriever.py` : BM25 sur les textes indexés
- `src/retrieval/hybrid_retriever.py` : fusion scores vector + BM25 (Reciprocal Rank Fusion ou somme pondérée)
- `src/retrieval/reranker.py` : wrapper bge-reranker-v2-m3
- `scripts/evaluer_retrieval.py` : réutiliser tel quel pour comparer

Critère de succès : Recall@5 >= 0.97 et MRR >= 0.903, avec dev04, dev06 et h12 corrigés.

# Journal d'avancement - Assistant Fiscal Tunisien

**État actuel** : Step 1.1 terminé et validé. Index Qdrant opérationnel avec 240 passages, retriever LangChain fonctionnel, protection anti-doublons active.

## Liste des étapes

### FAIT

**Step 1.1 : Indexation Qdrant avec BGE-M3**

**Step 1.2 : Recherche hybride (BM25 + vector) + reranking**
- À FAIRE

**Step 1.3 : Évaluation retrieval (30 questions dev)**
- À FAIRE

**Step 2 : Génération avec Groq**
- À FAIRE

**Step 3 : NLI verification avec mDeBERTa**
- À FAIRE

**Step 4 : Mécanisme d'abstention**
- À FAIRE

**Step 5 : Interface utilisateur**
- À FAIRE

**Step 6 : Évaluation finale (180 questions test)**
- À FAIRE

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

4. **Retriever LangChain** : Intégration pour chaînage
   - Fichier : `src/retrieval/langchain_retriever.py`
   - Classe `QdrantLangChainRetriever` hérite de `BaseRetriever`
   - Méthodes : `invoke()` (LangChain 0.2+) et `_get_relevant_documents()`
   - Déduplication côté retriever par passage ID (sécurité supplémentaire)
   - Factory : `create_retriever()` pour instanciation simple

5. **Scripts** :
   - `scripts/index_corpus.py` : Indexation avec options `--clear`, `--batch-size`
   - `scripts/clean_reindex.py` : Suppression + ré-indexation propre
   - `scripts/test_retriever.py` : Test avec 3 questions (validé)
   - `scripts/check_index_status.py` : Vérification rapide nombre de points

**Vérification** :
```bash
python scripts/check_index_status.py
# Sortie attendue : Points indexés: 240

python scripts/test_retriever.py
# Doit retourner 5 résultats pertinents pour 3 questions test
# Scores de similarité entre 0.4 et 0.7
```

**Décisions techniques** :

1. **Qdrant local vs Docker** : Mode local choisi
   - Docker non disponible sur machine dev
   - Qdrant local avec `path="./qdrant_data"` fonctionne bien
   - Performances suffisantes pour 240-1000 passages
   - Migration vers Qdrant server possible plus tard si besoin

2. **Qdrant vs ChromaDB** : Qdrant retenu
   - Plus puissant pour production (filtres, sharding, performance)
   - Compatible LangChain
   - Supporte metadata riches et filtrage complexe

3. **UUID déterministe** : MD5(passage_id) → UUID
   - Problème découvert : Qdrant rejette string IDs (`"code_irpp_is/2026/art1/1" is not a valid UUID`)
   - Solution : `hashlib.md5(passage_id.encode()).hexdigest()` converti en UUID
   - Avantage : déterministe, permet upsert automatique, pas de doublons

4. **Protection anti-doublons** :
   - Vérification par hash des passages avant indexation
   - Skip automatique des passages déjà présents
   - Relancer `python scripts/index_corpus.py` plusieurs fois → toujours 240 points

5. **LangChain integration** : Pour Step 1.2+
   - Retriever custom implémente BaseRetriever
   - Permet chaînage avec reranker, LLM, etc.
   - Compatible avec LCEL (LangChain Expression Language)

**Fichiers concernés** :
- `src/retrieval/embedder.py` (266 lignes)
- `src/retrieval/indexer.py` (308 lignes, fonction `passage_id_to_uuid()`)
- `src/retrieval/langchain_retriever.py` (125 lignes)
- `src/retrieval/__init__.py` (exports)
- `scripts/index_corpus.py` (CLI avec argparse)
- `scripts/clean_reindex.py` (nettoyage + ré-indexation)
- `scripts/test_retriever.py` (test avec 3 questions)
- `scripts/check_index_status.py` (vérification rapide)
- `tests/test_embedder.py` (tests unitaires)
- `tests/test_indexer.py` (tests unitaires)
- `config/models.yaml` (configuration modèles)

**Problèmes résolus** :

1. **Doublons lors de ré-indexation** : 512 points au lieu de 240
   - Cause : relancer `index_corpus.py` ajoutait sans vérifier
   - Solution : `skip_existing=True` par défaut + UUID déterministe

2. **ID invalide pour Qdrant** : String ID rejeté
   - Erreur : `Point id code_irpp_is/2026/art1/1 is not a valid UUID`
   - Solution : UUID déterministe via MD5 hash
   - Testé : upsert fonctionne, 240 points stables

3. **API LangChain** : `get_relevant_documents()` non trouvé
   - Cause : LangChain 0.2+ utilise `invoke()` au lieu de `get_relevant_documents()`
   - Solution : implémentation des deux méthodes pour compatibilité
   - `invoke()` et `_get_relevant_documents()` appellent `_search()`

**Métriques** :
- 240 passages indexés (100%)
- Dimension embeddings : 1024
- Taille index : 2.3 MB
- Temps indexation : ~18 minutes (0.2 passages/s sur CPU)
- Scores similarité cosine : 0.4-0.7 sur questions test

---

## Décisions globales du projet

### Modèles choisis

**Embeddings** : BAAI/bge-m3
- Raison : multilingue (arabe, français, anglais), SOTA sur retrieval, 1024 dim
- Alternative rejetée : text-embedding-3-small (OpenAI) → coût API

**Reranker** : BAAI/bge-reranker-v2-m3
- Raison : même famille que embedder, multilingue, améliore précision top-k

**LLM** : Groq API (llama-3.3-70b)
- Raison : latence faible, bon français, gratuit jusqu'à 30 req/min
- Alternative : Claude (meilleur mais coût élevé pour dev)

**NLI** : MoritzLaurer/mDeBERTa-v3-base-mnli-xnli
- Raison : multilingue (xnli), spécialisé entailment, 86% accuracy

### Architecture RAG

**Pipeline** :
1. Retrieval : Recherche hybride (dense BGE-M3 + sparse BM25)
2. Reranking : bge-reranker-v2-m3 sur top-20 → top-5
3. Generation : Groq LLM avec prompt + contexte
4. Verification : NLI entailment entre réponse et passages sources
5. Abstention : Si confiance NLI < seuil, refuser de répondre

**Seuils** (à calibrer Step 4) :
- Retrieval score minimum : 0.4
- NLI entailment minimum : 0.75
- Contradiction maximum : 0.15

### Format données

**JSONL passage** :
```json
{
  "id": "code_irpp_is/2026/art1/1",
  "document_id": "code_irpp_is",
  "edition": "2026",
  "article": "1",
  "passage": 1,
  "nb_passages_article": 1,
  "texte": "L'impôt sur le revenu...",
  "texte_indexe": "Article 1\nL'impôt sur le revenu...",
  "chapitre": "Chapitre I...",
  "section": "Section I...",
  "page_debut": 25,
  "pages": [25],
  "hash": "b25da618c43d62b4...",
  "chemin": "Chapitre I > Section I > Article 1"
}
```

### Multi-documents (future)

**Architecture supporte** :
- Plusieurs éditions : 2026, 2027, 2028 (via `edition` metadata)
- Plusieurs codes : IRPP/IS, TVA, etc. (via `document_id`)
- Filtrage Qdrant par metadata

**Ajout nouveau document** :
```bash
python scripts/parse_code.py data/raw/code_2027.pdf
python scripts/index_corpus.py --file data/processed/code_irpp_is_2027.jsonl
# Résultat : 480 points (240 + 240), pas de conflits
```

---

## Problèmes connus non résolus

Aucun pour Step 1.1.

**À surveiller pour Step 1.2+** :
- Performance sur CPU : indexation lente (18 min pour 240 passages)
  - Solution possible : GPU si disponible, ou Qdrant server avec optimisations
- Warnings HuggingFace : `get_sentence_embedding_dimension` deprecated
  - Non bloquant, juste FutureWarning à corriger plus tard
- Exception `msvcrt` lors de fermeture QdrantClient
  - Non bloquant, problème Windows avec portalocker, pas d'impact fonctionnel

---

## Prochaine étape : Step 1.2 - Recherche hybride + reranking

**Objectif** : Implémenter recherche hybride (BM25 + vector) et reranker pour améliorer précision retrieval.

**À faire** :
1. Implémenter BM25 retriever avec rank_bqm25
2. Créer HybridRetriever combinant vector + BM25
3. Intégrer bge-reranker-v2-m3 pour reranking
4. Tester avec même 3 questions, comparer résultats

**Fichiers à créer/modifier** :
- `src/retrieval/bm25_retriever.py` (BM25 avec rank_bqm25)
- `src/retrieval/hybrid_retriever.py` (fusion vector + BM25)
- `src/retrieval/reranker.py` (wrapper bge-reranker)
- `scripts/test_hybrid_retriever.py` (tests comparatifs)

**Critère de succès** :
- MRR@5 et Recall@5 améliorés vs vector seul
- Top-5 après reranking contient les bons articles

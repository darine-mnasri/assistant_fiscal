# Assistant Fiscal Tunisien

Assistant réglementaire pour le Code IRPP/IS tunisien. Combine recherche sémantique (RAG), vérification logique (NLI) et mécanisme d'abstention pour répondre aux questions fiscales avec haute fiabilité.

## Architecture

- **Corpus** : Code IRPP/IS 2026 (240 passages indexés)
- **Retrieval** : Recherche hybride (BGE-M3 embeddings + BM25) + reranking
- **Generation** : LLM via Groq API
- **Verification** : mDeBERTa-v3 pour Natural Language Inference
- **Abstention** : Seuils de confiance pour refuser si trop incertain

## Installation

```bash
# Créer environnement virtuel
python -m venv .venv
.venv\Scripts\Activate.ps1  # Windows

# Installer dépendances
pip install -r requirements.txt

# Indexer le corpus (première fois seulement)
python scripts/index_corpus.py
```

## Utilisation

```bash
# Vérifier l'index
python scripts/check_index_status.py

# Tester le retriever
python scripts/test_retriever.py

# Interface (à venir)
python scripts/run_app.py
```

## Structure

```
assistant_fiscal/
├── data/
│   ├── raw/              # PDF source
│   └── processed/        # JSONL indexable
├── src/
│   ├── retrieval/        # Embedder, Indexer, Retriever LangChain
│   ├── generation/       # (à venir)
│   ├── nli/              # (à venir)
│   └── interface/        # (à venir)
├── scripts/              # Scripts d'indexation et tests
├── tests/                # Tests unitaires
├── config/
│   └── models.yaml       # Configuration modèles
├── docs/
│   └── ETAPES.md         # Journal d'avancement détaillé
└── qdrant_data/          # Base vectorielle locale
```

## Configuration modèles

Voir `config/models.yaml` :
- Embeddings : BAAI/bge-m3 (1024 dim)
- Reranker : BAAI/bge-reranker-v2-m3
- LLM : Groq (llama-3.3-70b)
- NLI : MoritzLaurer/mDeBERTa-v3-base-mnli-xnli

## Documentation

Voir `docs/ETAPES.md` pour l'avancement détaillé, décisions techniques et état actuel du projet.

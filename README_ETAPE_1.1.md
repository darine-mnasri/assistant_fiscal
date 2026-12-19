# Étape 1.1 : Indexation Qdrant - Guide complet

## 📋 Objectif

Indexer le fichier `data/processed/code_irpp_is_2026.jsonl` dans Qdrant avec des embeddings vectoriels générés par BGE-M3.

## 🎯 Livrables créés

```
src/retrieval/
├── __init__.py          ✓ Module de retrieval
├── embedder.py          ✓ Wrapper BGE-M3
└── indexer.py           ✓ Indexation Qdrant

scripts/
├── index_corpus.py      ✓ Script d'indexation
└── test_embedder_simple.py  ✓ Test simple

tests/
├── test_embedder.py     ✓ Tests unitaires embedder
└── test_indexer.py      ✓ Tests unitaires indexer

TESTS_ETAPE_1.1.md       ✓ Guide de tests détaillé
```

## 🚀 Installation et setup

### 1. Installer les dépendances supplémentaires

Les dépendances de base sont déjà dans `requirements.txt`. Vérifiez qu'elles sont installées :

```bash
pip install sentence-transformers qdrant-client torch
```

### 2. Lancer Qdrant

**Option A : Avec Docker (recommandé)**
```bash
docker run -d -p 6333:6333 -p 6334:6334 --name qdrant qdrant/qdrant
```

**Option B : Sans Docker**
```bash
pip install qdrant-client[local]
```

### 3. Vérifier que Qdrant fonctionne

```bash
curl http://localhost:6333/
```

Ou avec Python :
```bash
python -c "from qdrant_client import QdrantClient; client = QdrantClient('localhost', 6333); print('Qdrant OK')"
```

## 🧪 Tests à lancer dans l'ordre

### Test rapide de l'embedder

```bash
python scripts/test_embedder_simple.py
```

**Résultat attendu** :
```
================================================================================
TEST SIMPLE DE L'EMBEDDER
================================================================================

[Test 1/4] Chargement du modèle BGE-M3...
  ✓ Embedder(model=BAAI/bge-m3, device=cpu, dim=1024)

[Test 2/4] Génération d'embedding pour un texte...
  ✓ Texte: Qu'est-ce que la résidence habituelle en Tunisie ?
  ✓ Dimension: 1024
  ✓ Premier élément: 0.023451

[Test 3/4] Génération d'embeddings pour plusieurs textes...
  ✓ Nombre de textes: 3
  ✓ Nombre de vecteurs: 3
  ✓ Dimension: 1024

[Test 4/4] Test de consistance...
  ✓ Différence entre deux embeddings du même texte: 0.0000000000
  ✓ Embeddings consistants

================================================================================
TOUS LES TESTS SONT PASSÉS ✓
================================================================================
```

### Indexation complète

```bash
python scripts/index_corpus.py
```

**Durée estimée** : 30-60 secondes (CPU), 10-20 secondes (GPU)

**Sortie attendue** : Voir `TESTS_ETAPE_1.1.md`

### Tests unitaires (optionnel)

```bash
# Activer l'environnement virtuel si nécessaire
.venv\Scripts\activate

# Lancer les tests
pytest tests/test_embedder.py -v
pytest tests/test_indexer.py -v
```

## 🔧 Utilisation des modules

### Embedder

```python
from src.retrieval.embedder import Embedder

# Créer l'embedder
embedder = Embedder(model_name="BAAI/bge-m3")

# Embedding d'un texte
vec = embedder.embed_text("Qu'est-ce que la résidence habituelle ?")
print(f"Dimension: {len(vec)}")  # 1024

# Batch d'embeddings
texts = ["Question 1", "Question 2", "Question 3"]
vecs = embedder.embed_batch(texts, batch_size=32, show_progress=True)
print(f"Nombre de vecteurs: {len(vecs)}")
```

### Indexer

```python
from src.retrieval.indexer import QdrantIndexer

# Créer l'indexeur
indexer = QdrantIndexer(collection_name="corpus_fiscal")

# Indexer un fichier JSONL
stats = indexer.index_jsonl("data/processed/code_irpp_is_2026.jsonl")
print(f"Indexés: {stats['indexed']} passages en {stats['time_seconds']:.2f}s")

# Statistiques
stats = indexer.get_stats()
print(f"Points dans Qdrant: {stats['points_count']}")
```

## 📊 Vérification du résultat

### Avec Python

```python
from qdrant_client import QdrantClient

client = QdrantClient('localhost', 6333)

# Info sur la collection
info = client.get_collection('corpus_fiscal')
print(f"Points: {info.points_count}")
print(f"Statut: {info.status}")

# Récupérer un exemple
result = client.scroll('corpus_fiscal', limit=1)
point = result[0][0]
print(f"\nExemple:")
print(f"  Article: {point.payload['article']}")
print(f"  Texte: {point.payload['texte'][:100]}...")
```

### Avec l'interface web Qdrant

Ouvrez dans votre navigateur : http://localhost:6333/dashboard

Vous verrez :
- Collection : `corpus_fiscal`
- Points count : 150 (ou votre nombre)
- Vectors : 1024 dimensions

## ✅ Critères de validation

Cochez chaque critère :

- [ ] Le modèle BGE-M3 se charge sans erreur
- [ ] Les embeddings ont une dimension de 1024
- [ ] Qdrant est accessible sur localhost:6333
- [ ] Tous les passages JSONL sont indexés (nombre correct)
- [ ] Les métadonnées sont présentes dans Qdrant
- [ ] Les tests unitaires passent (optionnel)
- [ ] Le statut de la collection est "green"

## 🐛 Problèmes fréquents

### 1. "Cannot connect to Qdrant"

**Cause** : Qdrant n'est pas démarré

**Solution** :
```bash
docker start qdrant
# ou
docker run -d -p 6333:6333 --name qdrant qdrant/qdrant
```

### 2. "Out of memory"

**Cause** : Pas assez de RAM pour le batch

**Solution** : Réduire la taille des batchs
```bash
python scripts/index_corpus.py --batch-size 8
```

### 3. "ModuleNotFoundError: No module named 'sentence_transformers'"

**Solution** :
```bash
pip install sentence-transformers
```

### 4. Le téléchargement du modèle est très lent

**Solution** : Le modèle BGE-M3 fait environ 1-2 GB. Première fois seulement.
```bash
# Afficher la progression
export TRANSFORMERS_VERBOSITY=info
python scripts/test_embedder_simple.py
```

### 5. "Dimension mismatch"

**Cause** : Collection existante avec mauvaise dimension

**Solution** : Supprimer et recréer
```bash
python -c "from qdrant_client import QdrantClient; QdrantClient('localhost', 6333).delete_collection('corpus_fiscal')"
python scripts/index_corpus.py
```

## 📈 Performances attendues

| Machine | CPU/GPU | Batch size | Temps total | Vitesse |
|---------|---------|------------|-------------|---------|
| Laptop CPU i7 | CPU | 32 | ~45s | 3-4 passages/s |
| Desktop CPU Ryzen | CPU | 32 | ~30s | 5 passages/s |
| GPU GTX 1660 | GPU | 32 | ~15s | 10 passages/s |
| GPU RTX 3080 | GPU | 64 | ~8s | 18 passages/s |

## 🎓 Concepts clés

### Embeddings
Représentation vectorielle d'un texte dans un espace de 1024 dimensions. Les textes similaires ont des vecteurs proches.

### BGE-M3
Modèle d'embedding multilingue de BAAI (Beijing Academy of AI). Supporte le français et l'anglais.

### Qdrant
Base de données vectorielle optimisée pour la recherche par similarité.

### Normalisation
Les vecteurs sont normalisés (norme = 1) pour permettre une recherche par similarité cosinus efficace.

## 📚 Ressources

- [Sentence Transformers](https://www.sbert.net/)
- [BGE-M3 sur HuggingFace](https://huggingface.co/BAAI/bge-m3)
- [Qdrant Documentation](https://qdrant.tech/documentation/)

## ➡️ Prochaine étape

Une fois l'Étape 1.1 validée, passez à **Étape 1.2 : Recherche vectorielle de base**.

Vous créerez le module `VectorRetriever` pour interroger le corpus :

```python
retriever = VectorRetriever()
results = retriever.search("Qu'est-ce que la résidence habituelle ?", top_k=5)
```

---

**Date de création** : [Votre date]  
**Statut** : ✅ Prêt à tester  
**Temps estimé** : 1-2 heures (incluant téléchargements)

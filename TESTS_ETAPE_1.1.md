# Tests Étape 1.1 : Indexation Qdrant

## Prérequis

### 1. Installer les dépendances
```bash
pip install sentence-transformers qdrant-client torch
```

### 2. Lancer Qdrant avec Docker
```bash
# Télécharger et lancer Qdrant
docker run -d -p 6333:6333 -p 6334:6334 --name qdrant qdrant/qdrant

# Vérifier que Qdrant tourne
curl http://localhost:6333/
```

**Réponse attendue** :
```json
{
  "title": "qdrant - vector search engine",
  "version": "..."
}
```

**Si Docker n'est pas disponible**, vous pouvez installer Qdrant localement :
```bash
pip install qdrant-client[local]
```

---

## Test 1.1.1 : Modèle BGE-M3 charge correctement

```bash
cd c:\Users\ASUS\Desktop\assistant_fiscal
python -c "from src.retrieval.embedder import Embedder; e = Embedder(); print('✓ Modèle chargé')"
```

**Résultat attendu** :
```
Chargement du modèle BAAI/bge-m3 sur cpu...
Modèle chargé. Dimension: 1024
✓ Modèle chargé
```

**Si erreur** : Le modèle sera téléchargé (1-2 GB). Assurez-vous d'avoir une connexion internet.

---

## Test 1.1.2 : Génération d'embedding

```bash
python -c "from src.retrieval.embedder import Embedder; e = Embedder(); vec = e.embed_text('Test'); print(f'Dimension: {len(vec)}')"
```

**Résultat attendu** :
```
Dimension: 1024
```

**Critère de validation** : ✅ Dimension = 1024

---

## Test 1.1.3 : Connexion Qdrant

```bash
python -c "from qdrant_client import QdrantClient; client = QdrantClient('localhost', port=6333); print('✓ Connecté'); print(client.get_collections())"
```

**Résultat attendu** :
```
✓ Connecté
CollectionsResponse(collections=[])
```

**Si erreur** : Vérifiez que Qdrant tourne avec `docker ps`

---

## Test 1.1.4 : Indexation complète

```bash
# Vérifier que le fichier JSONL existe
ls data/processed/code_irpp_is_2026.jsonl

# Lancer l'indexation
python scripts/index_corpus.py
```

**Résultat attendu** :
```
================================================================================
INDEXATION DU CORPUS FISCAL DANS QDRANT
================================================================================
Fichier: data/processed/code_irpp_is_2026.jsonl
Collection: corpus_fiscal
Qdrant: localhost:6333
...

[1/3] Chargement du modèle d'embeddings...
Chargement du modèle BAAI/bge-m3 sur cpu...
Modèle chargé. Dimension: 1024
  → Embedder(model=BAAI/bge-m3, device=cpu, dim=1024)

[2/3] Connexion à Qdrant...
Connexion à Qdrant (localhost:6333)...
Création de la collection 'corpus_fiscal'...
Collection créée avec dimension 1024
  → QdrantIndexer(collection=corpus_fiscal, points=0)

[3/3] Indexation du corpus...
150 passages chargés
Génération embeddings batch 1/5...
  → 32/150 passages indexés
Génération embeddings batch 2/5...
  → 64/150 passages indexés
...
Indexation terminée en 45.23s (3.3 passages/s)

================================================================================
INDEXATION TERMINÉE
================================================================================
Passages indexés: 150/150
Temps total: 45.23s
Vitesse: 3.3 passages/s

Points dans Qdrant: 150
Statut: green
================================================================================
```

**Critères de validation** : 
- ✅ Tous les passages indexés (150/150 ou votre nombre de passages)
- ✅ Aucune erreur
- ✅ Statut: green

**Note** : Le temps dépend de votre machine. Sur CPU : ~30-60s. Sur GPU : ~10-20s.

---

## Test 1.1.5 : Vérification dans Qdrant

```bash
python -c "
from qdrant_client import QdrantClient
client = QdrantClient('localhost', port=6333)
info = client.get_collection('corpus_fiscal')
print(f'Points: {info.points_count}')
print(f'Vecteurs: {info.vectors_count}')
print(f'Statut: {info.status}')

# Récupérer un point exemple
result = client.scroll('corpus_fiscal', limit=1)
point = result[0][0]
print(f'\nExemple de point:')
print(f'  Article: {point.payload[\"article\"]}')
print(f'  Texte: {point.payload[\"texte\"][:80]}...')
"
```

**Résultat attendu** :
```
Points: 150
Vecteurs: 150
Statut: <CollectionStatus.GREEN: 'green'>

Exemple de point:
  Article: 1
  Texte: L'impôt sur le revenu est dû par toute personne physique, quelle que soit sa...
```

**Critères de validation** :
- ✅ Nombre de points correct
- ✅ Métadonnées présentes (article, texte, document_id, etc.)

---

## Test 1.1.6 : Tests unitaires (optionnel mais recommandé)

```bash
# Lancer les tests unitaires
pytest tests/test_embedder.py -v
pytest tests/test_indexer.py -v
```

**Résultat attendu** :
```
tests/test_embedder.py::test_embedder_initialization PASSED
tests/test_embedder.py::test_embed_single_text PASSED
tests/test_embedder.py::test_embed_empty_text PASSED
tests/test_embedder.py::test_embed_batch PASSED
tests/test_embedder.py::test_embed_consistency PASSED
tests/test_embedder.py::test_different_texts_different_embeddings PASSED

tests/test_indexer.py::test_qdrant_connection PASSED
tests/test_indexer.py::test_indexer_initialization PASSED
tests/test_indexer.py::test_index_jsonl PASSED
tests/test_indexer.py::test_metadata_preserved PASSED

========== 10 passed in 25.43s ==========
```

**Critères de validation** : ✅ Tous les tests passent

---

## Test 1.1.7 : Test de réindexation

```bash
# Réindexer en supprimant l'ancienne collection
python scripts/index_corpus.py --clear
```

**Résultat attendu** : Même résultat que Test 1.1.4, avec un message supplémentaire :
```
Suppression de tous les points de 'corpus_fiscal'...
```

---

## Checklist de validation Étape 1.1 ✅

Cochez chaque critère validé :

- [ ] **Test 1.1.1** : BGE-M3 charge et génère des embeddings
- [ ] **Test 1.1.2** : Dimension des embeddings = 1024
- [ ] **Test 1.1.3** : Qdrant connecté et accessible
- [ ] **Test 1.1.4** : Tous les passages JSONL sont indexés (150/150)
- [ ] **Test 1.1.5** : Métadonnées présentes dans Qdrant
- [ ] **Test 1.1.6** : Tests unitaires passent (optionnel)
- [ ] **Test 1.1.7** : Réindexation fonctionne

---

## Troubleshooting

### Problème : "ModuleNotFoundError: No module named 'sentence_transformers'"
**Solution** :
```bash
pip install sentence-transformers
```

### Problème : "Cannot connect to Qdrant"
**Solution** : Vérifiez que Qdrant tourne
```bash
docker ps  # Doit montrer un container 'qdrant'
docker start qdrant  # Si arrêté
```

### Problème : "Out of memory" pendant l'indexation
**Solution** : Réduire la taille des batchs
```bash
python scripts/index_corpus.py --batch-size 8
```

### Problème : Le modèle télécharge très lentement
**Solution** : Utiliser un miroir HuggingFace
```bash
export HF_ENDPOINT=https://hf-mirror.com
python scripts/index_corpus.py
```

### Problème : "Dimension mismatch"
**Solution** : Supprimer la collection et recréer
```bash
python -c "from qdrant_client import QdrantClient; client = QdrantClient('localhost', 6333); client.delete_collection('corpus_fiscal')"
python scripts/index_corpus.py
```

---

## Résultat attendu de l'Étape 1.1

À la fin de cette étape, vous devez avoir :

1. ✅ Modèle BGE-M3 chargé et fonctionnel
2. ✅ Qdrant tournant en local
3. ✅ 150 passages indexés dans la collection `corpus_fiscal`
4. ✅ Métadonnées complètes dans chaque point
5. ✅ Script d'indexation utilisable et documenté
6. ✅ Tests unitaires qui passent

**Temps total estimé** : 1-2 heures (incluant téléchargements)

---

## Prochaine étape

Une fois l'Étape 1.1 validée, nous passerons à **Étape 1.2 : Recherche vectorielle de base**.

Vous pourrez alors interroger le corpus :
```python
from src.retrieval import VectorRetriever

retriever = VectorRetriever()
results = retriever.search("Qu'est-ce que la résidence habituelle ?", top_k=5)

for r in results:
    print(f"Article {r['article']}, score {r['score']:.3f}")
```

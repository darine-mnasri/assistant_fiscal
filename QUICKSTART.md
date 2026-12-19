# ⚡ Quick Start - Étape 1.1

> Démarrage rapide en 5 minutes

---

## 🎯 Objectif

Indexer 240 passages du Code IRPP/IS dans Qdrant avec des embeddings BGE-M3.

---

## 📋 Prérequis (vérifier en 1 min)

```bash
# Activer l'environnement virtuel
.venv\Scripts\activate

# Vérifier que tout est prêt
python scripts/check_step_1.1.py
```

✅ **Résultat attendu** : "ÉTAPE 1.1 PRÊTE À ÊTRE TESTÉE"

---

## 🚀 Lancer l'indexation (3 étapes)

### 1️⃣ Démarrer Qdrant (30 secondes)

```bash
docker run -d -p 6333:6333 --name qdrant qdrant/qdrant
```

**Vérifier** :
```bash
curl http://localhost:6333/
```

---

### 2️⃣ Tester l'embedder (1 minute)

```bash
python scripts/test_embedder_simple.py
```

✅ **Attendu** : "TOUS LES TESTS SONT PASSÉS ✓"

⚠️ **Première fois** : Téléchargement du modèle BGE-M3 (~1-2 GB). Comptez +10 min.

---

### 3️⃣ Indexer le corpus (1-2 minutes)

```bash
python scripts/index_corpus.py
```

✅ **Attendu** :
```
================================================================================
INDEXATION TERMINÉE
================================================================================
Passages indexés: 240/240
Temps total: XX.XXs
Points dans Qdrant: 240
Statut: green
================================================================================
```

---

## ✅ Vérification (30 secondes)

```bash
python -c "
from qdrant_client import QdrantClient
client = QdrantClient('localhost', 6333)
info = client.get_collection('corpus_fiscal')
print(f'✓ Points: {info.points_count}')
print(f'✓ Statut: {info.status}')
"
```

✅ **Attendu** :
```
✓ Points: 240
✓ Statut: <CollectionStatus.GREEN: 'green'>
```

---

## 🎉 C'est fait !

Vous avez maintenant :
- ✅ 240 passages indexés dans Qdrant
- ✅ Embeddings vectoriels dimension 1024
- ✅ Métadonnées complètes
- ✅ Base prête pour la recherche

---

## ➡️ Et après ?

**Prochaine étape** : Recherche vectorielle (Étape 1.2)

```python
# Ce que vous pourrez faire ensuite :
from src.retrieval import VectorRetriever

retriever = VectorRetriever()
results = retriever.search("Qu'est-ce que la résidence habituelle ?", top_k=5)

for r in results:
    print(f"Article {r['article']}, score {r['score']:.3f}")
```

---

## 🆘 Problème ?

| Erreur | Solution |
|--------|----------|
| "Cannot connect to Qdrant" | `docker start qdrant` |
| "Out of memory" | `python scripts/index_corpus.py --batch-size 8` |
| Autre | Consultez `TESTS_ETAPE_1.1.md` section Troubleshooting |

---

## 📚 Documentation complète

- `README.md` - Vue d'ensemble du projet
- `NEXT_STEPS.md` - Prochaines actions détaillées
- `TESTS_ETAPE_1.1.md` - Tests complets
- `STATUS.md` - État d'avancement

---

**Temps total** : ⏱️ **5 minutes** (hors téléchargement modèle)

🚀 **Vous êtes prêt pour l'Étape 1.2 !**

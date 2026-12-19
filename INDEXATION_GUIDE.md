# Guide d'indexation - Protection contre les doublons

## ✓ Protection automatique activée

Depuis maintenant, **tu peux relancer l'indexation autant de fois que tu veux sans créer de doublons**.

## Comportement par défaut (sans options)

```bash
python scripts/index_corpus.py
```

**Ce qui se passe :**
1. Vérifie les passages déjà indexés (par hash)
2. Skip automatiquement ceux qui existent déjà
3. Indexe seulement les nouveaux passages
4. **Résultat : toujours 240 points, jamais de doublons**

Exemple de sortie :
```
240 passages chargés
Vérification des passages déjà indexés...
  → 240 passages déjà présents (skipped)
  → 0 passages à indexer
Aucun nouveau passage à indexer
Points dans Qdrant: 240
```

## Options disponibles

### 1. Supprimer et ré-indexer tout (clean slate)

```bash
python scripts/index_corpus.py --clear
```

**Utilise ça quand :**
- Tu veux repartir de zéro
- Le modèle d'embeddings a changé
- Il y a des problèmes de corruption

**⚠ Attention :** Supprime TOUS les documents, même d'autres éditions (2027, 2028, etc.)

### 2. Forcer la ré-indexation (sans skip)

```bash
python scripts/clean_reindex.py
```

**Ce script :**
- Supprime le dossier `qdrant_data/`
- Recrée la collection
- Ré-indexe les 240 passages proprement

## Pour ajouter de nouveaux documents

### Exemple : Ajouter le code IRPP/IS 2027

1. Parse le nouveau document :
   ```bash
   python scripts/parse_code.py data/raw/code_2027.pdf
   ```

2. Indexe-le (il sera ajouté, pas de conflit) :
   ```bash
   python scripts/index_corpus.py --file data/processed/code_irpp_is_2027.jsonl
   ```

3. Résultat : **480 points** (240 de 2026 + 240 de 2027)

## Comment ça marche ?

### Protection par hash
Chaque passage a un hash unique basé sur :
- Le texte du passage
- Le document source
- L'article et le numéro de passage

Avant d'indexer, on vérifie :
```python
if passage["hash"] in existing_hashes:
    skip()  # Déjà indexé
else:
    index()  # Nouveau passage
```

### UUID déterministe depuis passage ID
Au lieu d'utiliser un UUID random, on génère un UUID **déterministe** depuis l'ID du passage :

```python
import hashlib
from uuid import UUID

passage_id = "code_irpp_is/2026/art1/1"
md5_hash = hashlib.md5(passage_id.encode('utf-8')).hexdigest()
qdrant_uuid = str(UUID(md5_hash))
# Résultat: "7af2bd2c-1c05-32a1-8d25-5e3d762928fa"
```

**Pourquoi UUID et pas string direct ?**
- ❌ Qdrant **rejette** les string IDs : `Point id code_irpp_is/2026/art1/1 is not a valid UUID`
- ✓ Qdrant **accepte** UUID ou integer
- ✓ UUID déterministe : même passage_id → toujours le même UUID
- ✓ Permet l'upsert automatique : même UUID écrase l'ancien point

## Vérification rapide

Pour vérifier combien de points tu as :

```bash
python scripts/check_index_status.py
```

Sortie attendue :
```
Points indexés: 240
```

## Résumé

| Commande | Effet | Quand l'utiliser |
|----------|-------|------------------|
| `python scripts/index_corpus.py` | Skip doublons, indexe nouveaux | **Par défaut** - relance sans risque |
| `python scripts/index_corpus.py --clear` | Supprime tout, ré-indexe | Repartir de zéro |
| `python scripts/clean_reindex.py` | Supprime dossier + ré-indexe | Nettoyage complet |
| `python scripts/check_index_status.py` | Affiche nombre de points | Vérification rapide |

**Message important :**
> Tu peux maintenant lancer `python scripts/index_corpus.py` demain, après-demain, ou 100 fois : tu auras toujours exactement 240 points, jamais 480 ou 720. ✓

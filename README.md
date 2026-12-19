# 🏦 Assistant Réglementaire Fiscal Tunisien (RAG + NLI)

> Un assistant intelligent pour juristes et chargés de conformité qui cite ses sources et sait dire "je ne sais pas"

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Status](https://img.shields.io/badge/status-en%20développement-yellow.svg)]()

---

## 📋 Description

Projet de fin d'études pour une banque tunisienne visant à créer un assistant réglementaire basé sur le Code IRPP/IS (Impôt sur le Revenu des Personnes Physiques et Impôt sur les Sociétés).

**Problématique** : Une réponse fausse ou non sourcée peut exposer la banque à des sanctions réglementaires.

**Solution** : Un assistant qui :
- ✅ Cite ses sources (article, page, édition)
- ✅ Vérifie ses affirmations avec NLI (Natural Language Inference)
- ✅ S'abstient de répondre quand il n'est pas sûr
- ✅ Compare 4 approches (RAG simple, confiance, NLI, combiné)

---

## 🎯 Objectifs

### Objectif général
Concevoir, développer et évaluer un assistant de question-réponse fiable sur la réglementation fiscale, basé sur le RAG et l'inférence textuelle (NLI).

### Question de recherche
> La vérification NLI, affirmation par affirmation, détecte-t-elle mieux les réponses non étayées qu'un score de confiance du générateur, et à quelle couverture pour un taux d'erreur donné ?

### 4 approches à comparer
1. **(A) RAG sans contrôle** - Baseline
2. **(B) Score de confiance** du générateur
3. **(C) Vérification NLI** affirmation par affirmation
4. **(D) Combinaison (B)+(C)** avec abstention calibrée

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    UTILISATEUR                          │
│          (Juriste, Chargé de conformité)                │
└────────────────────┬────────────────────────────────────┘
                     │ Question
                     ▼
┌─────────────────────────────────────────────────────────┐
│                 INTERFACE WEB                           │
│              (Streamlit / FastAPI)                      │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│                   PIPELINE RAG                          │
├─────────────────────────────────────────────────────────┤
│  1. RETRIEVAL (Recherche)                               │
│     ├─ Embeddings (BGE-M3)                              │
│     ├─ Recherche hybride (vectorielle + BM25)           │
│     └─ Reranking (bge-reranker-v2-m3)                   │
│                                                          │
│  2. GÉNÉRATION (LLM)                                    │
│     ├─ Prompt structuré                                 │
│     ├─ Groq API (gpt-oss-120b)                          │
│     └─ Citations obligatoires                           │
│                                                          │
│  3. VÉRIFICATION (NLI)                                  │
│     ├─ Extraction d'affirmations                        │
│     ├─ Vérification NLI (mDeBERTa-v3)                   │
│     ├─ Contrôle nombres/dates                           │
│     └─ Score de confiance                               │
│                                                          │
│  4. ABSTENTION (si score < seuil)                       │
│     └─ "Je ne peux pas répondre avec certitude"         │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│              BASE VECTORIELLE (Qdrant)                  │
│         240 passages du Code IRPP/IS 2026               │
│      (articles, métadonnées, embeddings 1024d)          │
└─────────────────────────────────────────────────────────┘
```

---

## 📦 Structure du projet

```
assistant_fiscal/
├── config/
│   └── models.yaml              # Configuration des modèles
├── data/
│   ├── raw/                     # PDF bruts
│   ├── processed/               # JSONL avec passages structurés
│   └── evaluation/              # Questions annotées
├── src/
│   ├── ingestion/
│   │   └── parse_code.py        # ✅ Parser PDF → JSONL
│   ├── retrieval/
│   │   ├── embedder.py          # ✅ Embeddings BGE-M3
│   │   ├── indexer.py           # ✅ Indexation Qdrant
│   │   ├── retriever.py         # ⏳ Recherche vectorielle
│   │   ├── bm25_index.py        # ⏳ Index BM25
│   │   ├── hybrid_retriever.py  # ⏳ Recherche hybride
│   │   └── reranker.py          # ⏳ Reranking
│   ├── generation/
│   │   ├── prompts.py           # ⏳ Templates de prompts
│   │   ├── generator.py         # ⏳ Génération avec LLM
│   │   └── citation_parser.py   # ⏳ Parsing des citations
│   ├── verification/
│   │   ├── claim_extractor.py   # ⏳ Extraction d'affirmations
│   │   ├── nli_model.py         # ⏳ Modèle NLI
│   │   ├── nli_verifier.py      # ⏳ Vérification NLI
│   │   └── number_checker.py    # ⏳ Contrôle nombres/dates
│   ├── pipeline.py              # ⏳ Orchestration complète
│   └── app/
│       ├── api.py               # ⏳ API FastAPI
│       └── ui.py                # ⏳ Interface Streamlit
├── scripts/
│   ├── index_corpus.py          # ✅ Indexation Qdrant
│   ├── test_embedder_simple.py  # ✅ Test rapide embedder
│   ├── check_step_1.1.py        # ✅ Vérification Étape 1.1
│   ├── evaluate.py              # ⏳ Évaluation des approches
│   └── compare_approaches.py    # ⏳ Comparaison A/B/C/D
├── tests/
│   ├── test_embedder.py         # ✅ Tests embedder
│   ├── test_indexer.py          # ✅ Tests indexer
│   └── test_*.py                # ⏳ Autres tests
├── requirements.txt             # ✅ Dépendances Python
├── pytest.ini                   # ✅ Configuration pytest
├── PLAN_DETAILLE_ETAPES.md      # ✅ Plan des 7 phases
├── LIVRABLES_ATTENDUS.md        # ✅ Spécifications complètes
└── README.md                    # ✅ Ce fichier
```

**Légende** :
- ✅ Implémenté et testé
- ⏳ En attente de développement

---

## 🚀 Installation

### Prérequis
- Python 3.10+
- Docker (pour Qdrant)
- 4 GB RAM minimum
- GPU recommandé (optionnel)

### 1. Cloner le projet
```bash
git clone [URL_DU_REPO]
cd assistant_fiscal
```

### 2. Créer l'environnement virtuel
```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
source .venv/bin/activate  # Linux/Mac
```

### 3. Installer les dépendances
```bash
pip install -r requirements.txt
```

### 4. Configurer l'API Groq
```bash
cp .env.example .env
# Éditer .env et ajouter votre clé API Groq
```

### 5. Lancer Qdrant
```bash
docker run -d -p 6333:6333 -p 6334:6334 --name qdrant qdrant/qdrant
```

---

## 🧪 Tests rapides

### Vérifier que tout est en place
```bash
python scripts/check_step_1.1.py
```

### Tester l'embedder
```bash
python scripts/test_embedder_simple.py
```

### Indexer le corpus (1-2 min)
```bash
python scripts/index_corpus.py
```

### Lancer les tests unitaires
```bash
pytest tests/ -v
```

---

## 📊 État d'avancement

| Phase | Statut | Durée | Fichiers |
|-------|--------|-------|----------|
| **Phase 0** : Parsing PDF | ✅ Terminé | - | 1 module |
| **Phase 1** : Retrieval | 🟡 En cours | 1 sem | 6 modules |
| ├─ Étape 1.1 : Indexation | ✅ Prêt à tester | 1j | 3 modules |
| ├─ Étape 1.2 : Recherche vectorielle | ⏳ À faire | 1j | 1 module |
| ├─ Étape 1.3 : Recherche hybride | ⏳ À faire | 1,5j | 2 modules |
| └─ Étape 1.4 : Reranking | ⏳ À faire | 1j | 1 module |
| **Phase 2** : Génération | ⏳ Planifié | 5j | 3 modules |
| **Phase 3** : Questions | ⏳ Planifié | 1 sem | 180+ questions |
| **Phase 4** : Vérification NLI | ⏳ Planifié | 1 sem | 4 modules |
| **Phase 5** : Approches avancées | ⏳ Planifié | 5j | 4 approches |
| **Phase 6** : Interface | ⏳ Planifié | 3j | API + UI |
| **Phase 7** : Rapport | ⏳ Planifié | 1 sem | Rapport final |

**Progression globale** : █████░░░░░░░░░░░░░░░ **10%** (Étape 1.1 prête)

---

## 🎓 Technologies utilisées

| Composant | Technologie | Version |
|-----------|-------------|---------|
| **Embeddings** | BGE-M3 | BAAI/bge-m3 |
| **Base vectorielle** | Qdrant | latest |
| **Reranker** | BGE-reranker-v2-m3 | BAAI |
| **Générateur** | Groq API | gpt-oss-120b |
| **NLI** | mDeBERTa-v3 | MoritzLaurer |
| **Framework RAG** | LangChain | latest |
| **API** | FastAPI | latest |
| **Interface** | Streamlit | latest |
| **Tests** | pytest | latest |

---

## 📚 Documentation

| Document | Description |
|----------|-------------|
| `README.md` | Vue d'ensemble du projet (ce fichier) |
| `PLAN_DETAILLE_ETAPES.md` | Plan complet des 7 phases avec tests |
| `LIVRABLES_ATTENDUS.md` | Spécifications détaillées (40 pages) |
| `NEXT_STEPS.md` | Prochaines actions à lancer |
| `README_ETAPE_1.1.md` | Guide complet Étape 1.1 |
| `TESTS_ETAPE_1.1.md` | Tests détaillés Étape 1.1 |
| `SUMMARY_SESSION.md` | Résumé de la session de travail |

---

## 🎯 Métriques cibles

| Métrique | Cible |
|----------|-------|
| **Recall@5** (retrieval) | > 85% |
| **Taux d'erreur** (réponses fournies) | < 5% |
| **Couverture** (questions traitées) | > 70% |
| **Précision citations** | > 95% |
| **Temps de réponse** | < 10s |

---

## 🤝 Contributeurs

- **Auteur principal** : [Votre nom]
- **Encadrement** : [Nom encadrant]
- **Institution** : [Nom université/banque]

---

## 📄 License

Ce projet est développé dans le cadre d'un projet de fin d'études. Voir le fichier `LICENSE` pour plus de détails.

---

## 🔗 Ressources

- [Sentence Transformers](https://www.sbert.net/)
- [BGE-M3 HuggingFace](https://huggingface.co/BAAI/bge-m3)
- [Qdrant Documentation](https://qdrant.tech/documentation/)
- [LangChain Docs](https://python.langchain.com/)
- [FastAPI](https://fastapi.tiangolo.com/)
- [Streamlit](https://streamlit.io/)

---

## 📞 Support

Pour toute question ou problème :
1. Consultez les guides dans le dossier racine
2. Vérifiez la section Troubleshooting de `TESTS_ETAPE_1.1.md`
3. Contactez [votre email]

---

## 🚦 Démarrage rapide

```bash
# 1. Installer et activer l'environnement
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 2. Lancer Qdrant
docker run -d -p 6333:6333 --name qdrant qdrant/qdrant

# 3. Indexer le corpus
python scripts/index_corpus.py

# 4. (Plus tard) Lancer l'interface
streamlit run src/app/ui.py
```

---

**Projet créé avec ❤️ pour améliorer la conformité réglementaire bancaire**

# 📊 Statut du projet - Assistant Fiscal RAG + NLI

**Dernière mise à jour** : [Aujourd'hui]

---

## 🚦 Vue d'ensemble

```
████░░░░░░░░░░░░░░░░ 10%  ÉTAPE 1.1 PRÊTE À TESTER
```

---

## 📋 Progression par phase

### Phase 0 : Préparation ✅ TERMINÉ
```
████████████████████ 100%
```
- ✅ Parsing PDF → JSONL (parse_code.py)
- ✅ 240 passages structurés
- ✅ Métadonnées complètes
- ✅ Scripts de vérification

---

### Phase 1 : Retrieval 🟡 EN COURS (10% → 100%)
```
██░░░░░░░░░░░░░░░░░░ 15%
```

#### Étape 1.1 : Indexation Qdrant ✅ PRÊT À TESTER (100%)
```
████████████████████ 100%
```
**Fichiers créés** : 10
- ✅ `src/retrieval/embedder.py` (266 lignes)
- ✅ `src/retrieval/indexer.py` (308 lignes)
- ✅ `scripts/index_corpus.py` (118 lignes)
- ✅ Tests unitaires (243 lignes)
- ✅ Documentation complète (3 guides)

**Tests à lancer** :
```bash
python scripts/check_step_1.1.py        # Vérification
python scripts/test_embedder_simple.py  # Test embedder
python scripts/index_corpus.py          # Indexation
```

**Critères de validation** :
- [ ] BGE-M3 charge et génère embeddings dimension 1024
- [ ] Qdrant accessible sur localhost:6333
- [ ] 240 passages indexés avec métadonnées
- [ ] Statut collection = "green"

---

#### Étape 1.2 : Recherche vectorielle ⏳ À FAIRE (0%)
```
░░░░░░░░░░░░░░░░░░░░ 0%
```
**Fichiers à créer** : 2
- ⏳ `src/retrieval/retriever.py` - Recherche par similarité
- ⏳ `scripts/test_search.py` - Interface de test

**Critères de succès** :
- [ ] Recherche vectorielle fonctionne
- [ ] Recall@5 > 70% sur 10 questions

**Temps estimé** : 1 jour

---

#### Étape 1.3 : Recherche hybride ⏳ À FAIRE (0%)
```
░░░░░░░░░░░░░░░░░░░░ 0%
```
**Fichiers à créer** : 2
- ⏳ `src/retrieval/bm25_index.py` - Index BM25
- ⏳ `src/retrieval/hybrid_retriever.py` - Combinaison

**Critères de succès** :
- [ ] Index BM25 construit
- [ ] Recherche hybride fonctionne
- [ ] Recall@5 > 80%

**Temps estimé** : 1,5 jour

---

#### Étape 1.4 : Reranking ⏳ À FAIRE (0%)
```
░░░░░░░░░░░░░░░░░░░░ 0%
```
**Fichiers à créer** : 1
- ⏳ `src/retrieval/reranker.py` - Reranking BGE

**Critères de succès** :
- [ ] Reranker fonctionne
- [ ] Recall@5 > 85%
- [ ] MRR > 0.70

**Temps estimé** : 1 jour

**Bilan Phase 1** : Retrieval complet et performant

---

### Phase 2 : Génération ⏳ PLANIFIÉ (0%)
```
░░░░░░░░░░░░░░░░░░░░ 0%
```
**Fichiers à créer** : 3
- ⏳ `src/generation/prompts.py`
- ⏳ `src/generation/generator.py`
- ⏳ `src/generation/citation_parser.py`

**Critères de succès** :
- [ ] Pipeline RAG simple (Approche A) fonctionne
- [ ] Citations correctes dans 90% des cas
- [ ] 20 questions testées, scores > 3.5/5

**Temps estimé** : 5 jours

---

### Phase 3 : Questions d'évaluation ⏳ PLANIFIÉ (0%)
```
░░░░░░░░░░░░░░░░░░░░ 0%
```
**À créer** : 180-230 questions annotées
- ⏳ 30 questions DEV
- ⏳ 50 questions CALIBRATION
- ⏳ 100-150 questions TEST

**Critères de succès** :
- [ ] ~30% questions hors corpus
- [ ] Types variés (simple, multi-passage, temporelle, etc.)
- [ ] Affirmations annotées (étayées/non étayées)

**Temps estimé** : 1 semaine

---

### Phase 4 : Vérification NLI ⏳ PLANIFIÉ (0%)
```
░░░░░░░░░░░░░░░░░░░░ 0%
```
**Fichiers à créer** : 4
- ⏳ `src/verification/claim_extractor.py`
- ⏳ `src/verification/nli_model.py`
- ⏳ `src/verification/nli_verifier.py`
- ⏳ `src/verification/number_checker.py`

**Critères de succès** :
- [ ] Extraction affirmations fonctionne
- [ ] Modèle NLI opérationnel
- [ ] Vérification complète sur 20 questions

**Temps estimé** : 1 semaine

---

### Phase 5 : Approches avancées ⏳ PLANIFIÉ (0%)
```
░░░░░░░░░░░░░░░░░░░░ 0%
```
**Approches à implémenter** : 4
- ⏳ (B) Score de confiance du générateur
- ⏳ (C) Pipeline avec NLI
- ⏳ (D) Combinaison + abstention calibrée
- ⏳ Comparaison des 4 approches

**Critères de succès** :
- [ ] 4 approches évaluées sur test set
- [ ] Courbes risque-couverture générées
- [ ] Seuil d'abstention calibré

**Temps estimé** : 5 jours

---

### Phase 6 : Interface ⏳ PLANIFIÉ (0%)
```
░░░░░░░░░░░░░░░░░░░░ 0%
```
**Fichiers à créer** : 2
- ⏳ `src/app/api.py` - API FastAPI
- ⏳ `src/app/ui.py` - Interface Streamlit

**Critères de succès** :
- [ ] API fonctionne (endpoints /query, /health)
- [ ] Interface Streamlit utilisable
- [ ] Démo ajout nouveau PDF prête

**Temps estimé** : 3 jours

---

### Phase 7 : Rapport et soutenance ⏳ PLANIFIÉ (0%)
```
░░░░░░░░░░░░░░░░░░░░ 0%
```
**Livrables** :
- ⏳ Rapport final (15-25 pages)
- ⏳ Slides de soutenance (15-20 slides)
- ⏳ Script de démo testé

**Temps estimé** : 1 semaine

---

## 📊 Statistiques du code

| Catégorie | Fichiers | Lignes | Statut |
|-----------|----------|--------|--------|
| **Ingestion** | 1 | 500+ | ✅ Fait |
| **Retrieval** | 2/6 | 700/2000 | 🟡 33% |
| **Génération** | 0/3 | 0/800 | ⏳ 0% |
| **Vérification** | 0/4 | 0/1000 | ⏳ 0% |
| **Pipeline** | 0/1 | 0/300 | ⏳ 0% |
| **Interface** | 0/2 | 0/500 | ⏳ 0% |
| **Scripts** | 5/10 | 450/900 | 🟡 50% |
| **Tests** | 2/15 | 240/1500 | 🟡 16% |
| **Total** | **10/42** | **1890/7500** | **🟡 25%** |

---

## 🎯 Objectifs à court terme

### Cette semaine
- [ ] Valider Étape 1.1 (Indexation) ← **MAINTENANT**
- [ ] Implémenter Étape 1.2 (Recherche vectorielle)
- [ ] Implémenter Étape 1.3 (Recherche hybride)

### Semaine prochaine
- [ ] Terminer Phase 1 (Reranking)
- [ ] Commencer Phase 2 (Génération)

### Ce mois
- [ ] Phases 1-3 terminées
- [ ] 30-50 questions créées
- [ ] Baseline RAG opérationnel

---

## 🔥 Priorités immédiates

1. **🚨 URGENT** : Lancer les tests de l'Étape 1.1
   ```bash
   python scripts/check_step_1.1.py
   python scripts/test_embedder_simple.py
   python scripts/index_corpus.py
   ```

2. **📋 IMPORTANT** : Valider la checklist Étape 1.1
   - Voir `ETAPE_1.1_RESUME.md`

3. **➡️ SUIVANT** : Commencer Étape 1.2 (Recherche vectorielle)
   - Créer `src/retrieval/retriever.py`

---

## 🏆 Jalons (Milestones)

| Jalon | Date cible | Statut |
|-------|-----------|--------|
| M1 : Retrieval complet | Fin semaine 1 | ⏳ |
| M2 : RAG simple opérationnel | Fin semaine 2 | ⏳ |
| M3 : 100+ questions annotées | Fin semaine 3 | ⏳ |
| M4 : Vérification NLI | Fin semaine 4 | ⏳ |
| M5 : 4 approches comparées | Fin semaine 5 | ⏳ |
| M6 : Interface complète | Fin semaine 6 | ⏳ |
| M7 : Rapport final | Fin semaine 7 | ⏳ |

---

## 📈 Métriques de qualité

| Métrique | Cible | Actuel | Statut |
|----------|-------|--------|--------|
| **Recall@5** | > 85% | - | ⏳ |
| **MRR** | > 0.70 | - | ⏳ |
| **Taux d'erreur** | < 5% | - | ⏳ |
| **Couverture** | > 70% | - | ⏳ |
| **Précision citations** | > 95% | - | ⏳ |
| **Temps réponse** | < 10s | - | ⏳ |

---

## 🐛 Problèmes connus

Aucun pour le moment. L'Étape 1.1 est prête à être testée.

---

## 📝 Notes

- **Première exécution** : Le modèle BGE-M3 sera téléchargé (~1-2 GB). Comptez 10-15 min.
- **Performances** : Sur CPU i7, l'indexation prend ~1-2 min pour 240 passages.
- **Qdrant** : Docker est recommandé mais pas obligatoire (mode local disponible).

---

## 🎓 Prochaine action

**Lancer les tests de l'Étape 1.1** en suivant le guide `NEXT_STEPS.md`.

---

**Bon courage ! 🚀**

Mettez à jour ce fichier après chaque étape validée.

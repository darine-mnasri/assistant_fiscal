# Livrables attendus - Assistant Réglementaire Fiscal Banque Tunisienne

## Contexte métier
**Client** : Banque tunisienne  
**Utilisateurs** : Juristes et chargés de conformité  
**Besoin** : Assistant qui répond aux questions sur la réglementation fiscale tunisienne applicable au secteur bancaire  
**Risque** : Une réponse fausse ou non sourcée = sanction réglementaire pour la banque

---

## 1. Livrables techniques

### 1.1 Corpus de données traité ✅ (DÉJÀ FAIT)
- [x] Code IRPP/IS édition 2026 au format JSONL structuré
- [x] Métadonnées : document_id, édition, article, pages, statut, renvois
- [x] ~75 000 tokens, ~100 articles
- [x] Scripts de vérification (contrôle_auto.py, verifier_article.py)

**Statut** : ✅ Terminé - votre parse_code.py fonctionne bien

---

### 1.2 Système RAG fonctionnel
#### 1.2.1 Pipeline d'ingestion ✅ (DÉJÀ FAIT)
- [x] Extraction PDF → texte
- [x] Parsing intelligent (articles, chapitres, sections, notes)
- [x] Découpage en passages (~1800 caractères)
- [x] Génération JSONL avec métadonnées

#### 1.2.2 Module de retrieval (À FAIRE)
- [ ] Indexation dans Qdrant
  - [ ] Embeddings avec BGE-M3
  - [ ] Métadonnées pour filtrage
- [ ] Recherche hybride
  - [ ] Dense (vectorielle)
  - [ ] Lexicale (BM25)
  - [ ] Reranking avec bge-reranker-v2-m3
- [ ] Gestion des renvois entre articles

#### 1.2.3 Module de génération (À FAIRE)
- [ ] Prompt structuré pour génération avec citations obligatoires
- [ ] Intégration API Groq (déjà configuré)
- [ ] Température = 0 (reproductibilité)
- [ ] Format de réponse :
  ```
  Réponse : [texte de la réponse]
  
  Sources :
  - Article X, page Y, [extrait pertinent]
  - Article Z, page W, [extrait pertinent]
  ```

#### 1.2.4 Module de vérification NLI (À FAIRE)
- [ ] Découpage de la réponse en affirmations atomiques
- [ ] Vérification de chaque affirmation contre les passages sources
- [ ] Modèle : mDeBERTa-v3-base-xnli-multilingual-nli-2mil7
- [ ] Labels : ENTAILMENT / CONTRADICTION / NEUTRAL
- [ ] Règles de contrôle pour nombres, dates, pourcentages

#### 1.2.5 Mécanisme d'abstention (À FAIRE)
- [ ] Calcul de score de confiance du générateur (approche b)
- [ ] Combinaison score NLI + score générateur (approche d)
- [ ] Seuil d'abstention calibré sur jeu de calibration
- [ ] Message : "Je ne peux pas répondre avec certitude, les sources disponibles sont insuffisantes"

---

### 1.3 Jeu de questions d'évaluation (À FAIRE)
**Obligatoire pour comparer les 4 approches**

#### Spécifications :
- [ ] **100 à 200 questions** rédigées manuellement
- [ ] **~30% sans réponse** dans le corpus (pièges)
- [ ] **Types variés** :
  - Questions simples : "Quel est le taux d'IR sur les salaires ?"
  - Questions multi-passages : "Quelles exceptions à cette règle ?"
  - Questions temporelles : "Quelle règle s'applique en 2027 ?"
  - Questions sur articles abrogés
  - Questions hors corpus (TVA, douane, autre...)
- [ ] **Annotation** : pour chaque question
  - Réponse attendue
  - Articles sources
  - Liste des affirmations
  - Pour chaque affirmation : ÉTAYÉE / NON ÉTAYÉE
  - Relecture par 2 personnes (au moins 30% des questions)

#### Découpage :
- **Développement** : 30 questions (pour tests pendant dev)
- **Calibration** : 50 questions (réglage seuil d'abstention)
- **Test** : 70-120 questions (évaluation finale, JAMAIS vu avant)

**⚠️ VIGILANCE** : Ne PAS générer ces questions avec le LLM que vous allez évaluer !

---

### 1.4 Code source organisé (À FAIRE)
```
assistant_fiscal/
├── config/
│   ├── models.yaml              ✅ FAIT
│   └── documents.yaml           ⏳ Si extension multi-docs
├── data/
│   ├── raw/                     ✅ FAIT
│   ├── processed/               ✅ FAIT
│   └── evaluation/              ⏳ À CRÉER
│       ├── dev_questions.jsonl
│       ├── calibration_questions.jsonl
│       └── test_questions.jsonl
├── src/
│   ├── ingestion/
│   │   └── parse_code.py        ✅ FAIT
│   ├── retrieval/
│   │   ├── embedder.py          ⏳ À FAIRE
│   │   ├── indexer.py           ⏳ À FAIRE
│   │   ├── retriever.py         ⏳ À FAIRE
│   │   └── reranker.py          ⏳ À FAIRE
│   ├── generation/
│   │   ├── generator.py         ⏳ À FAIRE
│   │   └── prompts.py           ⏳ À FAIRE
│   ├── verification/
│   │   ├── nli_verifier.py      ⏳ À FAIRE
│   │   ├── claim_extractor.py   ⏳ À FAIRE
│   │   └── number_checker.py    ⏳ À FAIRE
│   ├── pipeline.py              ⏳ À FAIRE (orchestration)
│   └── app/
│       ├── api.py               ⏳ À FAIRE (FastAPI)
│       └── ui.py                ⏳ À FAIRE (Streamlit)
├── scripts/
│   ├── controle_auto.py         ✅ FAIT
│   ├── verifier_article.py      ✅ FAIT
│   ├── evaluate.py              ⏳ À FAIRE
│   └── compare_approaches.py    ⏳ À FAIRE
├── tests/
│   └── test_*.py                ⏳ Tests unitaires
├── requirements.txt             ✅ FAIT
└── README.md                    ⏳ Documentation
```

---

## 2. Évaluation scientifique

### 2.1 Métriques par niveau

#### Niveau Retrieval (recherche)
- [ ] **Recall@5** : % de questions où la bonne réponse est dans les 5 premiers passages
- [ ] **MRR** (Mean Reciprocal Rank) : position moyenne du premier passage pertinent

#### Niveau Réponse
- [ ] **Exactitude** : réponse correcte (jugement manuel)
- [ ] **Complétude** : réponse complète (toutes les informations pertinentes)

#### Niveau Citations
- [ ] **Précision des citations** : % de citations qui soutiennent réellement l'affirmation
- [ ] **Rappel des citations** : % des sources pertinentes citées

#### Niveau Détection (vérification NLI)
- [ ] **Précision** : % des affirmations marquées "non étayées" qui le sont vraiment
- [ ] **Rappel** : % des affirmations réellement non étayées qui sont détectées

#### Niveau Abstention (métier)
- [ ] **Courbes risque-couverture** :
  ```
  Couverture = % de questions auxquelles le système répond
  Risque = % d'erreurs parmi les réponses fournies
  ```
- [ ] **Taux d'erreur à couverture fixée** : par exemple, à 70% de couverture, quel taux d'erreur ?

---

### 2.2 Comparaison des 4 approches

#### Tableau de résultats attendu :

| Approche | Couverture | Taux d'erreur | Précision NLI | Rappel NLI | Temps réponse |
|----------|-----------|---------------|---------------|------------|---------------|
| (a) RAG sans contrôle | 100% | ? % | - | - | ~2s |
| (b) Score confiance | ~80% | ? % | - | - | ~3s |
| (c) Vérification NLI | ~70% | ? % | ? % | ? % | ~5s |
| (d) Combinaison (b)+(c) | ~70% | ? % | ? % | ? % | ~5s |

**Hypothèse à valider** : (c) ou (d) réduisent le taux d'erreur vs (a), au prix d'une couverture moindre.

#### Script d'évaluation :
```python
# scripts/compare_approaches.py
def evaluate_approach(approach_name, questions, threshold=None):
    results = []
    for q in questions:
        response = run_pipeline(q, approach=approach_name, threshold=threshold)
        results.append({
            'question': q['id'],
            'answered': response['answered'],  # True si pas abstention
            'correct': judge_correctness(response, q['expected']),
            'claims_verified': response.get('nli_scores', []),
        })
    
    # Calculs
    coverage = sum(r['answered'] for r in results) / len(results)
    errors = sum(r['answered'] and not r['correct'] for r in results)
    error_rate = errors / sum(r['answered'] for r in results) if coverage > 0 else 0
    
    return {
        'approach': approach_name,
        'coverage': coverage,
        'error_rate': error_rate,
        'results': results
    }

# Comparaison
for approach in ['rag_simple', 'confidence', 'nli', 'combined']:
    metrics = evaluate_approach(approach, test_questions)
    print(metrics)
```

---

## 3. Application de démonstration

### 3.1 API FastAPI (À FAIRE)

**Endpoints** :
```python
POST /api/query
{
  "question": "Quel est le taux d'IR sur les salaires en 2026 ?",
  "edition": "2026",  # Optionnel
  "approach": "combined"  # ou "rag_simple", "nli", etc.
}

Response:
{
  "question": "...",
  "answered": true,  # false si abstention
  "response": "Le taux d'IR sur les salaires...",
  "sources": [
    {
      "article": "44",
      "page": 73,
      "passage": "Les traitements, salaires...",
      "document_id": "code_irpp_is",
      "edition": "2026"
    }
  ],
  "confidence_score": 0.87,
  "verification": {
    "claims": [
      {
        "text": "Le taux d'IR est de 35%",
        "entailment_score": 0.92,
        "verified": true
      }
    ],
    "all_verified": true
  },
  "metadata": {
    "approach": "combined",
    "retrieval_time": 1.2,
    "generation_time": 2.1,
    "verification_time": 1.5
  }
}
```

### 3.2 Interface Streamlit (À FAIRE)

**Écrans** :
1. **Page principale** : Poser une question
   - Zone de texte pour la question
   - Sélection édition (2026, 2027...)
   - Sélection approche (RAG simple, NLI, combiné)
   - Bouton "Rechercher"

2. **Résultats** :
   - Réponse (ou message d'abstention)
   - Score de confiance (jauge visuelle)
   - Sources citées (articles, pages, extraits)
   - Détail de vérification (affirmations vérifiées ✓ ou ✗)

3. **Page d'administration** :
   - Ajout nouvelle édition (upload PDF)
   - Statistiques (nb questions, taux abstention, temps réponse)

---

## 4. Rapport final et soutenance

### 4.1 Rapport écrit (15-25 pages)

**Structure recommandée** :

1. **Introduction** (2 pages)
   - Contexte : banque tunisienne, besoin de conformité fiscale
   - Problématique : risque de réponses fausses = sanctions
   - Objectif : assistant fiable qui sait s'abstenir

2. **État de l'art** (2 pages)
   - RAG (Retrieval-Augmented Generation)
   - NLI (Natural Language Inference)
   - Mécanismes d'abstention dans les systèmes de QA

3. **Données et corpus** (2 pages)
   - Description du Code IRPP/IS
   - Statistiques (nb articles, tokens, notes de bas de page)
   - Jeu de questions (répartition, types, annotation)

4. **Méthodologie** (4 pages)
   - Architecture du système (schémas)
   - Pipeline d'ingestion (parsing, métadonnées)
   - Pipeline de réponse (recherche, génération, vérification)
   - 4 approches comparées

5. **Implémentation** (3 pages)
   - Choix techniques (modèles, hyperparamètres)
   - Défis rencontrés (parsing complexe, notes de bas de page, renvois)
   - Solutions apportées

6. **Évaluation** (5 pages)
   - Protocole expérimental
   - Résultats par approche (tableaux, graphiques)
   - Courbes risque-couverture
   - Analyse des erreurs (types, causes)
   - Comparaison des approches

7. **Démonstration** (1 page)
   - Captures d'écran de l'interface
   - Exemples de questions/réponses

8. **Discussion** (2 pages)
   - Réponse à la question de recherche
   - Limites (corpus unique, génération française seule, etc.)
   - Perspectives (extension multi-documents, jurisprudence, etc.)

9. **Conclusion** (1 page)

10. **Annexes**
    - Code source (extraits clés)
    - Exemples de questions annotées
    - Résultats détaillés

---

### 4.2 Soutenance (20-30 minutes + questions)

**Plan suggéré** :

1. **Introduction** (3 min)
   - Contexte métier : banque tunisienne
   - Problème : réponses fausses = sanctions
   - Solution : assistant avec vérification et abstention

2. **Démonstration LIVE** (5 min) ⚠️ **IMPORTANT**
   - Lancer l'interface Streamlit
   - Poser 3-4 questions :
     - Question simple → réponse avec sources
     - Question hors corpus → abstention
     - Question avec vérification NLI → afficher détails
   - **Montrer l'ajout d'un nouveau PDF** (édition 2027 simulée)

3. **Architecture technique** (5 min)
   - Schéma du système (ingestion + réponse)
   - Composants clés (retrieval, génération, NLI)

4. **Évaluation et résultats** (7 min)
   - Jeu de questions (100-200, 30% hors corpus)
   - Comparaison des 4 approches (tableau, graphiques)
   - Courbe risque-couverture
   - Exemple : "À 70% de couverture, approche (d) donne X% d'erreur vs Y% pour approche (a)"

5. **Conclusion** (2 min)
   - Réponse à la question de recherche
   - Limites et perspectives

6. **Questions du jury** (10-15 min)

**Points à préparer pour les questions** :
- Pourquoi ce corpus ? → Public, structuré, représentatif
- Pourquoi ces modèles ? → Open source, multilingues, licence permissive
- Résultats négatifs ? → Les présenter honnêtement
- Coût ? → Groq API (génération), embeddings locaux (gratuit)
- Déploiement ? → Docker, FastAPI, Qdrant en local ou cloud

---

## 5. Calendrier de travail (estimation)

| Phase | Durée | Livrables |
|-------|-------|-----------|
| ✅ Cadrage et parsing | 1 semaine | parse_code.py, JSONL ✅ |
| ⏳ **Retrieval (search)** | **1 semaine** | indexer.py, retriever.py |
| ⏳ **Génération** | **3 jours** | generator.py, prompts |
| ⏳ **Jeu de questions (DEV)** | **2 jours** | 30 questions pour tests |
| ⏳ **Baseline (a)** | **2 jours** | RAG simple bout-en-bout |
| ⏳ **Vérification NLI (c)** | **1 semaine** | nli_verifier.py, claim extraction |
| ⏳ **Jeu complet + annotation** | **1 semaine** | 100-200 questions annotées |
| ⏳ **Approches (b) et (d)** | **3 jours** | Score confiance, combinaison |
| ⏳ **Évaluation finale** | **3 jours** | Scripts eval, comparaisons |
| ⏳ **Interface (API + UI)** | **3 jours** | FastAPI + Streamlit |
| ⏳ **Rapport** | **1 semaine** | Document final |
| ⏳ **Préparation soutenance** | **2 jours** | Slides, démo |

**Total estimé** : 6-7 semaines de travail

---

## 6. Critères de réussite

### Version minimale acceptable :
- [x] Corpus traité (Code IRPP/IS 2026) ✅
- [ ] RAG simple fonctionnel (approche a)
- [ ] Vérification NLI (approche c)
- [ ] 100 questions annotées
- [ ] Comparaison (a) vs (c) sur jeu de test
- [ ] Interface de démonstration basique
- [ ] Rapport avec résultats

### Version complète :
- [ ] 4 approches comparées
- [ ] Mécanisme d'abstention calibré
- [ ] 150-200 questions annotées
- [ ] Courbes risque-couverture
- [ ] Analyse détaillée des erreurs
- [ ] Interface pro (FastAPI + Streamlit)
- [ ] Démonstration d'ajout nouveau PDF
- [ ] Rapport complet + soutenance

---

## 7. Indicateurs métier (ce qui compte pour la banque)

| Indicateur | Cible souhaitable | Mesure |
|------------|-------------------|--------|
| **Taux d'erreur** (parmi réponses fournies) | < 5% | Questions répondues incorrectement / Questions répondues |
| **Couverture** (% questions traitées) | > 70% | Questions répondues / Total questions |
| **Précision des citations** | > 95% | Citations correctes / Total citations |
| **Temps de réponse** | < 10s | Temps retrieval + generation + vérification |
| **Coût par requête** | < 0,01 DT | API calls (Groq) + compute |

**Trade-off clé** : Plus de vérification → moins d'erreurs mais moins de couverture

**Objectif final** : Trouver le bon équilibre pour votre banque.

---

## 8. Points de vigilance ⚠️

1. **Questions de test** : NE PAS les générer avec le LLM à évaluer
2. **Versioning textes** : Gérer abrogations, modifications (via métadonnées)
3. **Annotation** : Relecture par 2 personnes (au moins 30% des questions)
4. **Seuil d'abstention** : Réglé sur calibration, JAMAIS sur test
5. **Reproductibilité** : Fixer les seeds, versions de modèles
6. **Résultats négatifs** : Les présenter honnêtement dans le rapport
7. **Démo live** : Tester 10 fois avant la soutenance !

---

## Résumé : Ce qu'il reste à faire

### 🔴 Priorité HAUTE (MVP fonctionnel)
1. Module retrieval (indexation Qdrant + recherche)
2. Module génération (prompt avec citations)
3. Pipeline bout-en-bout (approche a)
4. 30 questions de DEV pour tester

### 🟡 Priorité MOYENNE (évaluation)
5. Module vérification NLI (approche c)
6. Jeu complet 100-200 questions annotées
7. Approches (b) et (d)
8. Scripts d'évaluation et comparaison

### 🟢 Priorité BASSE (finitions)
9. Interface FastAPI + Streamlit
10. Tests unitaires
11. Documentation
12. Rapport final

**Voulez-vous qu'on commence par le module retrieval (indexation + recherche) ?**

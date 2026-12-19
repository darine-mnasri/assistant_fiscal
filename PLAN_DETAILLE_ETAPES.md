# Plan détaillé des étapes - Assistant Fiscal RAG + NLI

## Principe : Développement incrémental avec tests à chaque étape

Chaque étape produit un livrable testable et fonctionnel. On ne passe à l'étape suivante que quand la précédente est validée.

---

## 📋 Vue d'ensemble des étapes

```
PHASE 1 : Retrieval (Recherche)
├── Étape 1.1 : Indexation simple (Qdrant + embeddings)
├── Étape 1.2 : Recherche vectorielle de base
├── Étape 1.3 : Recherche hybride (vectorielle + BM25)
└── Étape 1.4 : Reranking

PHASE 2 : Génération
├── Étape 2.1 : Prompt structuré + génération simple
├── Étape 2.2 : Parsing des citations
└── Étape 2.3 : Pipeline RAG complet (Approche A)

PHASE 3 : Questions d'évaluation
├── Étape 3.1 : 30 questions de développement
├── Étape 3.2 : 50 questions de calibration
└── Étape 3.3 : 100-150 questions de test

PHASE 4 : Vérification NLI
├── Étape 4.1 : Extraction d'affirmations
├── Étape 4.2 : Modèle NLI
├── Étape 4.3 : Vérification affirmation par affirmation
└── Étape 4.4 : Règles de contrôle (nombres, dates)

PHASE 5 : Approches avancées
├── Étape 5.1 : Score de confiance du générateur (Approche B)
├── Étape 5.2 : Pipeline avec NLI (Approche C)
├── Étape 5.3 : Combinaison + abstention calibrée (Approche D)
└── Étape 5.4 : Comparaison des 4 approches

PHASE 6 : Interface et déploiement
├── Étape 6.1 : API FastAPI
├── Étape 6.2 : Interface Streamlit
└── Étape 6.3 : Démonstration ajout nouveau PDF

PHASE 7 : Rapport et soutenance
├── Étape 7.1 : Analyse des résultats
└── Étape 7.2 : Rédaction rapport + préparation soutenance
```

---

# PHASE 1 : RETRIEVAL (Recherche) - 1 semaine

## Étape 1.1 : Indexation simple dans Qdrant ⏰ 1 jour

### Objectif
Indexer le fichier JSONL dans Qdrant avec des embeddings vectoriels.

### Fichiers à créer
```
src/retrieval/
├── __init__.py
├── embedder.py      # Wrapper pour BGE-M3
└── indexer.py       # Indexation dans Qdrant
```

### Livrables
1. **embedder.py** : Classe pour générer des embeddings
   ```python
   class Embedder:
       def __init__(self, model_name="BAAI/bge-m3"):
           # Charger le modèle BGE-M3
           
       def embed_text(self, text: str) -> list[float]:
           # Générer embedding pour un texte
           
       def embed_batch(self, texts: list[str]) -> list[list[float]]:
           # Générer embeddings pour plusieurs textes (optimisé)
   ```

2. **indexer.py** : Indexation dans Qdrant
   ```python
   class QdrantIndexer:
       def __init__(self, collection_name="corpus_fiscal", embedder=None):
           # Initialiser client Qdrant
           # Créer collection si n'existe pas
           
       def index_jsonl(self, jsonl_path: str):
           # Lire JSONL
           # Générer embeddings pour chaque passage
           # Uploader dans Qdrant avec métadonnées
           
       def get_stats(self):
           # Statistiques : nb passages indexés, etc.
   ```

3. **Script d'indexation** : `scripts/index_corpus.py`
   ```python
   # Script pour lancer l'indexation
   # Charge config/models.yaml
   # Indexe data/processed/code_irpp_is_2026.jsonl
   # Affiche progression et temps
   ```

### Tests à réaliser

**Test 1.1.1 : Modèle BGE-M3 charge correctement**
```bash
python -c "from src.retrieval.embedder import Embedder; e = Embedder(); print('OK')"
```
**Attendu** : Pas d'erreur, modèle chargé

**Test 1.1.2 : Génération d'embedding**
```bash
python -c "from src.retrieval.embedder import Embedder; 
e = Embedder(); 
vec = e.embed_text('Test'); 
print(f'Dimension: {len(vec)}')"
```
**Attendu** : Dimension = 1024 (BGE-M3)

**Test 1.1.3 : Connexion Qdrant**
```bash
docker run -d -p 6333:6333 qdrant/qdrant  # Lancer Qdrant en local
python -c "from qdrant_client import QdrantClient; 
client = QdrantClient('localhost', port=6333); 
print(client.get_collections())"
```
**Attendu** : Liste des collections (vide au début)

**Test 1.1.4 : Indexation complète**
```bash
python scripts/index_corpus.py
```
**Attendu** :
```
Chargement JSONL : 150 passages
Génération embeddings : 100%
Indexation dans Qdrant : 100%
Terminé : 150 passages indexés en 45s
```

**Test 1.1.5 : Vérification dans Qdrant**
```python
# tests/test_indexation.py
def test_all_passages_indexed():
    client = QdrantClient('localhost', port=6333)
    info = client.get_collection('corpus_fiscal')
    assert info.points_count == 150  # Nb attendu
    
def test_metadata_present():
    result = client.scroll('corpus_fiscal', limit=1)
    point = result[0][0]
    assert 'article' in point.payload
    assert 'page_debut' in point.payload
    assert 'texte' in point.payload
```

**Critères de validation Étape 1.1** ✅
- [ ] BGE-M3 charge et génère des embeddings
- [ ] Qdrant tourne en local
- [ ] Tous les passages JSONL sont indexés
- [ ] Métadonnées présentes dans Qdrant
- [ ] Tests unitaires passent

---

## Étape 1.2 : Recherche vectorielle de base ⏰ 1 jour

### Objectif
Implémenter la recherche par similarité vectorielle (dense retrieval).

### Fichiers à créer
```
src/retrieval/
├── retriever.py     # Recherche dans Qdrant
└── utils.py         # Fonctions utilitaires
```

### Livrables

1. **retriever.py** : Classe de recherche
   ```python
   class VectorRetriever:
       def __init__(self, collection_name="corpus_fiscal", embedder=None):
           self.client = QdrantClient(...)
           self.embedder = embedder
           
       def search(
           self, 
           query: str, 
           top_k: int = 5,
           filters: dict = None  # ex: {"edition": "2026"}
       ) -> list[dict]:
           # Générer embedding de la question
           # Rechercher dans Qdrant
           # Retourner passages avec scores
           
       def search_by_article(self, article: str) -> list[dict]:
           # Rechercher par numéro d'article (métadonnées)
   ```

2. **Script de test interactif** : `scripts/test_search.py`
   ```python
   # Poser des questions en ligne de commande
   # Afficher les top-5 passages retrouvés
   # Afficher scores de similarité
   ```

### Tests à réaliser

**Test 1.2.1 : Recherche simple**
```bash
python scripts/test_search.py "Qu'est-ce que la résidence habituelle ?"
```
**Attendu** :
```
Question : Qu'est-ce que la résidence habituelle ?

Top 5 résultats :
1. [Score: 0.87] Article 2, page 25
   "Sont considérés comme ayant une résidence habituelle en Tunisie : 
    1- les personnes qui y disposent d'une habitation principale..."
   
2. [Score: 0.72] Article 3, page 26
   "L'impôt est également dû par les personnes physiques non résidentes..."
   
...
```

**Test 1.2.2 : Questions diverses**
Créer 10 questions simples et vérifier que les bons articles sont retrouvés :
```python
test_cases = [
    {
        "question": "Quel est le taux de l'impôt sur les salaires ?",
        "expected_article": "44"  # Vérifier que article 44 est dans top-5
    },
    {
        "question": "Qu'est-ce qu'un chef de famille ?",
        "expected_article": "5"
    },
    # ... 8 autres
]

for case in test_cases:
    results = retriever.search(case["question"], top_k=5)
    articles_found = [r['article'] for r in results]
    assert case["expected_article"] in articles_found, f"Article {case['expected_article']} non trouvé"
```

**Test 1.2.3 : Filtres par métadonnées**
```python
# Recherche uniquement édition 2026
results = retriever.search(
    "Quel est le taux d'IR ?", 
    filters={"edition": "2026"}
)
assert all(r['edition'] == "2026" for r in results)

# Recherche dans un article spécifique
results = retriever.search_by_article("44")
assert all(r['article'] == "44" for r in results)
```

**Test 1.2.4 : Recall@5 sur 10 questions**
```python
# Calculer Recall@5 : dans combien de cas la bonne réponse est dans le top-5 ?
correct = 0
for case in test_cases:
    results = retriever.search(case["question"], top_k=5)
    if case["expected_article"] in [r['article'] for r in results]:
        correct += 1
        
recall_at_5 = correct / len(test_cases)
print(f"Recall@5 : {recall_at_5:.1%}")
```
**Attendu** : Recall@5 > 70% (baseline)

**Critères de validation Étape 1.2** ✅
- [ ] Recherche vectorielle fonctionne
- [ ] Top-5 résultats pertinents pour questions simples
- [ ] Filtres par métadonnées marchent
- [ ] Recall@5 > 70% sur 10 questions de test
- [ ] Script interactif utilisable

---

## Étape 1.3 : Recherche hybride (vectorielle + BM25) ⏰ 1,5 jour

### Objectif
Combiner recherche vectorielle et lexicale (BM25) pour améliorer la pertinence.

### Fichiers à créer/modifier
```
src/retrieval/
├── bm25_index.py    # Index BM25
└── hybrid_retriever.py  # Combinaison vectoriel + BM25
```

### Livrables

1. **bm25_index.py** : Index BM25 sur le corpus
   ```python
   from rank_bm25 import BM25Okapi
   
   class BM25Index:
       def __init__(self, passages: list[dict]):
           # Tokeniser les textes
           # Créer index BM25
           
       def search(self, query: str, top_k: int = 30) -> list[tuple]:
           # Recherche lexicale
           # Retourner (passage_id, score)
           
       def save(self, path: str):
           # Sauvegarder l'index
           
       @classmethod
       def load(cls, path: str):
           # Charger l'index sauvegardé
   ```

2. **hybrid_retriever.py** : Combinaison des deux approches
   ```python
   class HybridRetriever:
       def __init__(self, vector_retriever, bm25_index):
           self.vector_ret = vector_retriever
           self.bm25 = bm25_index
           
       def search(
           self, 
           query: str, 
           top_k_candidates: int = 30,  # Récupérer 30 candidats
           top_k_final: int = 5,
           alpha: float = 0.5  # Poids vectoriel vs lexical
       ) -> list[dict]:
           # Recherche vectorielle (top 30)
           # Recherche BM25 (top 30)
           # Combiner scores : score_final = alpha * vec + (1-alpha) * bm25
           # Retourner top-5 après fusion
   ```

3. **Script de construction de l'index BM25** : `scripts/build_bm25.py`

### Tests à réaliser

**Test 1.3.1 : Index BM25 construit**
```bash
python scripts/build_bm25.py
```
**Attendu** :
```
Construction index BM25...
Tokenisation : 150 passages
Index sauvegardé : data/processed/bm25_index.pkl
```

**Test 1.3.2 : Recherche BM25 seule**
```python
bm25 = BM25Index.load("data/processed/bm25_index.pkl")
results = bm25.search("résidence habituelle Tunisie", top_k=5)
# Vérifier que les mots-clés sont bien matchés
```

**Test 1.3.3 : Comparaison vectoriel vs BM25 vs hybride**
```python
query = "Quel est le taux d'impôt sur les salaires ?"

# Approche 1 : Vectoriel seul
vec_results = vector_retriever.search(query, top_k=5)

# Approche 2 : BM25 seul
bm25_results = bm25_index.search(query, top_k=5)

# Approche 3 : Hybride
hybrid_results = hybrid_retriever.search(query, top_k=5, alpha=0.5)

print("=== Vectoriel ===")
for r in vec_results:
    print(f"Article {r['article']}, score {r['score']:.3f}")
    
print("\n=== BM25 ===")
# ...

print("\n=== Hybride ===")
# ...
```

**Test 1.3.4 : Optimisation du paramètre alpha**
```python
# Tester différents alpha sur 10 questions
for alpha in [0.0, 0.3, 0.5, 0.7, 1.0]:
    correct = 0
    for case in test_cases:
        results = hybrid_retriever.search(case["question"], alpha=alpha)
        if case["expected_article"] in [r['article'] for r in results]:
            correct += 1
    recall = correct / len(test_cases)
    print(f"Alpha={alpha:.1f} : Recall@5={recall:.1%}")
```
**Attendu** : Identifier le meilleur alpha (souvent entre 0.5 et 0.7)

**Test 1.3.5 : Recall@5 amélioré**
**Attendu** : Recall@5 > 80% (amélioration vs vectoriel seul)

**Critères de validation Étape 1.3** ✅
- [ ] Index BM25 construit et sauvegardé
- [ ] Recherche hybride fonctionne
- [ ] Alpha optimal identifié
- [ ] Recall@5 amélioré (> 80%)
- [ ] Comparaison vectoriel/BM25/hybride documentée

---

## Étape 1.4 : Reranking ⏰ 1 jour

### Objectif
Affiner le classement des 30 candidats avec un modèle de reranking (BGE-reranker-v2-m3).

### Fichiers à créer
```
src/retrieval/
└── reranker.py      # Modèle de reranking
```

### Livrables

1. **reranker.py** : Wrapper pour le reranker
   ```python
   class Reranker:
       def __init__(self, model_name="BAAI/bge-reranker-v2-m3"):
           # Charger le modèle de reranking
           
       def rerank(
           self, 
           query: str, 
           passages: list[dict], 
           top_k: int = 5
       ) -> list[dict]:
           # Calculer score de pertinence query-passage
           # Reclasser les passages
           # Retourner top-k après reranking
   ```

2. **Intégration dans HybridRetriever**
   ```python
   class HybridRetriever:
       def __init__(self, vector_retriever, bm25_index, reranker=None):
           # ...
           
       def search(
           self, 
           query: str, 
           top_k_candidates: int = 30,
           top_k_final: int = 5,
           use_reranking: bool = True
       ) -> list[dict]:
           # 1. Recherche hybride (top 30)
           candidates = self._hybrid_search(query, top_k_candidates)
           
           # 2. Reranking (si activé)
           if use_reranking and self.reranker:
               candidates = self.reranker.rerank(query, candidates, top_k_final)
           else:
               candidates = candidates[:top_k_final]
               
           return candidates
   ```

### Tests à réaliser

**Test 1.4.1 : Modèle de reranking charge**
```python
from src.retrieval.reranker import Reranker
reranker = Reranker()
print("Reranker chargé avec succès")
```

**Test 1.4.2 : Reranking sur un exemple**
```python
query = "Qu'est-ce que la résidence habituelle ?"

# Récupérer 30 candidats
candidates = hybrid_retriever.search(query, top_k_candidates=30, use_reranking=False)

# Reranker
reranked = reranker.rerank(query, candidates, top_k=5)

print("=== Avant reranking ===")
for i, c in enumerate(candidates[:5], 1):
    print(f"{i}. Article {c['article']}, score {c['score']:.3f}")
    
print("\n=== Après reranking ===")
for i, r in enumerate(reranked, 1):
    print(f"{i}. Article {r['article']}, score {r['rerank_score']:.3f}")
```

**Test 1.4.3 : Comparaison avec/sans reranking**
```python
for case in test_cases:
    # Sans reranking
    results_no_rerank = hybrid_retriever.search(
        case["question"], use_reranking=False
    )
    
    # Avec reranking
    results_rerank = hybrid_retriever.search(
        case["question"], use_reranking=True
    )
    
    # Position de l'article attendu
    pos_no_rerank = [r['article'] for r in results_no_rerank].index(case["expected_article"]) + 1 if case["expected_article"] in [r['article'] for r in results_no_rerank] else None
    
    pos_rerank = [r['article'] for r in results_rerank].index(case["expected_article"]) + 1 if case["expected_article"] in [r['article'] for r in results_rerank] else None
    
    print(f"{case['question']}")
    print(f"  Sans reranking: position {pos_no_rerank}")
    print(f"  Avec reranking: position {pos_rerank}")
```

**Test 1.4.4 : MRR (Mean Reciprocal Rank)**
```python
def calculate_mrr(test_cases, retriever, use_reranking):
    reciprocal_ranks = []
    for case in test_cases:
        results = retriever.search(case["question"], use_reranking=use_reranking)
        articles = [r['article'] for r in results]
        if case["expected_article"] in articles:
            rank = articles.index(case["expected_article"]) + 1
            reciprocal_ranks.append(1 / rank)
        else:
            reciprocal_ranks.append(0)
    return sum(reciprocal_ranks) / len(reciprocal_ranks)

mrr_no_rerank = calculate_mrr(test_cases, hybrid_retriever, use_reranking=False)
mrr_rerank = calculate_mrr(test_cases, hybrid_retriever, use_reranking=True)

print(f"MRR sans reranking: {mrr_no_rerank:.3f}")
print(f"MRR avec reranking: {mrr_rerank:.3f}")
```
**Attendu** : MRR amélioré avec reranking

**Test 1.4.5 : Temps de réponse**
```python
import time

for use_reranking in [False, True]:
    times = []
    for case in test_cases:
        start = time.time()
        retriever.search(case["question"], use_reranking=use_reranking)
        times.append(time.time() - start)
    
    print(f"{'Avec' if use_reranking else 'Sans'} reranking: {sum(times)/len(times):.2f}s en moyenne")
```
**Attendu** : < 3s avec reranking

**Critères de validation Étape 1.4** ✅
- [ ] Reranker fonctionne
- [ ] MRR amélioré vs sans reranking
- [ ] Recall@5 final > 85%
- [ ] Temps de réponse acceptable (< 3s)
- [ ] Configuration finale dans config/models.yaml

**📊 Bilan Phase 1 : Retrieval complet et testé**
- Recall@5 > 85%
- MRR > 0.70
- Temps < 3s
- Code modulaire et testé

---

# PHASE 2 : GÉNÉRATION - 5 jours

## Étape 2.1 : Prompt structuré + génération simple ⏰ 2 jours

### Objectif
Générer une réponse avec citations à partir des passages retrouvés.

### Fichiers à créer
```
src/generation/
├── __init__.py
├── prompts.py       # Templates de prompts
└── generator.py     # Appel API Groq
```

### Livrables

1. **prompts.py** : Templates de prompts
   ```python
   SYSTEM_PROMPT = """Tu es un assistant expert en réglementation fiscale tunisienne.
   Tu réponds aux questions des juristes et chargés de conformité d'une banque.
   
   RÈGLES IMPORTANTES :
   1. Base ta réponse UNIQUEMENT sur les passages fournis
   2. Cite TOUJOURS tes sources (article, page)
   3. Si les passages ne permettent pas de répondre, dis "Je ne peux pas répondre avec certitude"
   4. Sois précis et cite les articles de loi
   5. Réponds en français
   """
   
   def build_user_prompt(question: str, passages: list[dict]) -> str:
       prompt = f"Question : {question}\n\n"
       prompt += "Passages pertinents du Code IRPP/IS :\n\n"
       
       for i, p in enumerate(passages, 1):
           prompt += f"[Passage {i}]\n"
           prompt += f"Article {p['article']}, page {p['page_debut']}\n"
           prompt += f"{p['texte']}\n"
           if p.get('notes_bas_de_page'):
               prompt += f"Notes : {' '.join(p['notes_bas_de_page'])}\n"
           prompt += "\n"
       
       prompt += "Réponds à la question en citant les articles et pages utilisés."
       return prompt
   ```

2. **generator.py** : Appel API
   ```python
   class Generator:
       def __init__(self, provider="groq", model="openai/gpt-oss-120b", temperature=0):
           self.client = # Initialiser client Groq
           self.model = model
           self.temperature = temperature
           
       def generate(
           self, 
           question: str, 
           passages: list[dict],
           max_tokens: int = 800
       ) -> dict:
           # Construire prompt
           user_prompt = build_user_prompt(question, passages)
           
           # Appeler API
           response = self.client.chat.completions.create(
               model=self.model,
               messages=[
                   {"role": "system", "content": SYSTEM_PROMPT},
                   {"role": "user", "content": user_prompt}
               ],
               temperature=self.temperature,
               max_tokens=max_tokens
           )
           
           return {
               "response": response.choices[0].message.content,
               "model": self.model,
               "tokens": response.usage.total_tokens,
               "passages_used": passages
           }
   ```

### Tests à réaliser

**Test 2.1.1 : Clé API Groq configurée**
```bash
python -c "import os; from dotenv import load_dotenv; load_dotenv(); print('OK' if os.getenv('GROQ_API_KEY') else 'ERREUR: Clé manquante')"
```

**Test 2.1.2 : Génération simple**
```python
from src.retrieval.hybrid_retriever import HybridRetriever
from src.generation.generator import Generator

retriever = HybridRetriever(...)
generator = Generator()

question = "Qu'est-ce que la résidence habituelle en Tunisie ?"

# Retrieval
passages = retriever.search(question, top_k=5)

# Génération
result = generator.generate(question, passages)

print("Question:", question)
print("\nRéponse:", result["response"])
print(f"\nTokens utilisés: {result['tokens']}")
```

**Attendu** : Réponse cohérente avec citations

**Test 2.1.3 : Format du prompt**
```python
# Vérifier que le prompt contient bien :
user_prompt = build_user_prompt(question, passages)
assert "Question :" in user_prompt
assert "Article" in user_prompt
assert "page" in user_prompt
assert all(f"[Passage {i}]" in user_prompt for i in range(1, 6))
print("Format du prompt validé")
```

**Test 2.1.4 : Test sur 5 questions variées**
```python
test_questions = [
    "Qu'est-ce qu'un chef de famille ?",
    "Quel est le taux d'IR sur les salaires ?",
    "Qui est considéré comme résident en Tunisie ?",
    "Quelles sont les conditions de la résidence habituelle ?",
    "Que dit l'article 2 ?"
]

for q in test_questions:
    passages = retriever.search(q, top_k=5)
    result = generator.generate(q, passages)
    print(f"\nQ: {q}")
    print(f"R: {result['response'][:200]}...")
```

**Test 2.1.5 : Vérification manuelle qualité**
Pour chaque réponse ci-dessus, vérifier :
- [ ] La réponse est en français
- [ ] La réponse cite des articles
- [ ] La réponse est cohérente avec les passages
- [ ] Pas d'hallucination évidente

**Critères de validation Étape 2.1** ✅
- [ ] API Groq fonctionne
- [ ] Génération produit des réponses
- [ ] Citations présentes dans les réponses
- [ ] Pas d'erreurs sur 5 questions de test
- [ ] Temps < 5s par question

---

## Étape 2.2 : Parsing des citations ⏰ 1 jour

### Objectif
Extraire et structurer les citations de la réponse générée.

### Fichiers à créer
```
src/generation/
└── citation_parser.py   # Extraction des citations
```

### Livrables

1. **citation_parser.py** : Parser les citations
   ```python
   class CitationParser:
       def parse_response(self, response_text: str) -> dict:
           """
           Parse la réponse pour extraire :
           - Le texte de la réponse
           - Les citations (articles, pages mentionnés)
           """
           # Regex pour détecter "article X" ou "article X bis"
           # Regex pour détecter "page Y"
           
           return {
               "response_text": response_text,
               "citations": [
                   {"type": "article", "value": "2", "text": "..."},
                   {"type": "page", "value": "25", "text": "..."},
               ]
           }
       
       def verify_citations(
           self, 
           citations: list[dict], 
           passages_used: list[dict]
       ) -> dict:
           """
           Vérifie que les articles/pages citées correspondent aux passages utilisés
           """
           cited_articles = {c['value'] for c in citations if c['type'] == 'article'}
           available_articles = {p['article'] for p in passages_used}
           
           valid_citations = cited_articles & available_articles
           invalid_citations = cited_articles - available_articles
           
           return {
               "valid": list(valid_citations),
               "invalid": list(invalid_citations),
               "precision": len(valid_citations) / len(cited_articles) if cited_articles else 0
           }
   ```

### Tests à réaliser

**Test 2.2.1 : Parsing citations article**
```python
parser = CitationParser()

text = "Selon l'article 2, page 25, la résidence habituelle..."
citations = parser.parse_response(text)

assert len(citations["citations"]) >= 2
assert any(c["type"] == "article" and c["value"] == "2" for c in citations["citations"])
assert any(c["type"] == "page" and c["value"] == "25" for c in citations["citations"])
```

**Test 2.2.2 : Parsing citations complexes**
```python
text = "Les articles 44 et 49 bis, pages 73-75, précisent..."
citations = parser.parse_response(text)
# Vérifier qu'on détecte "44", "49 bis"
```

**Test 2.2.3 : Vérification citations vs passages**
```python
question = "Qu'est-ce que la résidence habituelle ?"
passages = retriever.search(question, top_k=5)
result = generator.generate(question, passages)

parsed = parser.parse_response(result["response"])
verification = parser.verify_citations(parsed["citations"], passages)

print(f"Citations valides: {verification['valid']}")
print(f"Citations invalides: {verification['invalid']}")
print(f"Précision: {verification['precision']:.1%}")
```
**Attendu** : Précision > 90% (peu de citations invalides)

**Test 2.2.4 : Test sur 10 questions**
```python
precisions = []
for q in test_questions_10:
    passages = retriever.search(q, top_k=5)
    result = generator.generate(q, passages)
    parsed = parser.parse_response(result["response"])
    verif = parser.verify_citations(parsed["citations"], passages)
    precisions.append(verif['precision'])

print(f"Précision moyenne des citations: {sum(precisions)/len(precisions):.1%}")
```

**Critères de validation Étape 2.2** ✅
- [ ] Parser détecte articles et pages
- [ ] Gère les suffixes (bis, ter, etc.)
- [ ] Vérifie cohérence citations/passages
- [ ] Précision > 90% sur 10 questions

---

## Étape 2.3 : Pipeline RAG complet (Approche A) ⏰ 2 jours

### Objectif
Assembler retrieval + génération en un pipeline complet (Approche A : RAG sans contrôle).

### Fichiers à créer
```
src/
├── pipeline.py          # Pipeline orchestration
└── config_loader.py     # Charger config/models.yaml
```

### Livrables

1. **pipeline.py** : Pipeline complet
   ```python
   class RAGPipeline:
       def __init__(self, config_path="config/models.yaml"):
           # Charger config
           # Initialiser retriever
           # Initialiser generator
           # Initialiser parser
           
       def run(
           self, 
           question: str,
           top_k: int = 5,
           filters: dict = None
       ) -> dict:
           # 1. Retrieval
           start_retrieval = time.time()
           passages = self.retriever.search(question, top_k=top_k, filters=filters)
           time_retrieval = time.time() - start_retrieval
           
           # 2. Génération
           start_generation = time.time()
           result = self.generator.generate(question, passages)
           time_generation = time.time() - start_generation
           
           # 3. Parsing citations
           parsed = self.parser.parse_response(result["response"])
           verification = self.parser.verify_citations(
               parsed["citations"], 
               passages
           )
           
           return {
               "question": question,
               "response": result["response"],
               "passages": passages,
               "citations": parsed["citations"],
               "citation_verification": verification,
               "timings": {
                   "retrieval": time_retrieval,
                   "generation": time_generation,
                   "total": time_retrieval + time_generation
               },
               "metadata": {
                   "approach": "rag_simple",
                   "model": result["model"],
                   "tokens": result["tokens"]
               }
           }
   ```

2. **Script CLI** : `scripts/query.py`
   ```python
   # Interface ligne de commande
   # python scripts/query.py "Votre question ici"
   ```

3. **Notebook de démonstration** : `notebooks/demo_rag_simple.ipynb`

### Tests à réaliser

**Test 2.3.1 : Pipeline bout-en-bout**
```bash
python scripts/query.py "Qu'est-ce que la résidence habituelle ?"
```
**Attendu** :
```
Question: Qu'est-ce que la résidence habituelle ?

Réponse:
Selon l'article 2 du Code IRPP/IS (page 25), sont considérés comme ayant 
une résidence habituelle en Tunisie :
1- les personnes qui y disposent d'une habitation principale
2- les personnes qui y séjournent au moins 183 jours...

Sources utilisées:
- Article 2, page 25
- Article 3, page 26

Citations vérifiées: 2/2 ✓

Temps: 2.3s (retrieval: 0.8s, génération: 1.5s)
```

**Test 2.3.2 : Test sur 10 questions variées**
```python
pipeline = RAGPipeline()

results = []
for q in test_questions_10:
    result = pipeline.run(q)
    results.append(result)
    
# Statistiques
avg_time = sum(r["timings"]["total"] for r in results) / len(results)
avg_citation_precision = sum(r["citation_verification"]["precision"] for r in results) / len(results)

print(f"Temps moyen: {avg_time:.2f}s")
print(f"Précision citations: {avg_citation_precision:.1%}")
```

**Test 2.3.3 : Question hors corpus**
```python
result = pipeline.run("Quel est le taux de TVA normal en Tunisie ?")
# La TVA n'est pas dans le Code IRPP/IS
# Vérifier que la réponse indique l'absence d'information
```

**Test 2.3.4 : Évaluation manuelle sur 20 questions**
Créer un fichier `data/evaluation/manual_eval_20.jsonl` avec 20 questions.

Pour chaque question, noter :
- Exactitude (0-5) : réponse correcte ?
- Complétude (0-5) : toutes les infos pertinentes ?
- Citations (0-5) : sources correctement citées ?

```python
import json

with open("data/evaluation/manual_eval_20.jsonl") as f:
    questions = [json.loads(line) for line in f]

for q_data in questions:
    result = pipeline.run(q_data["question"])
    
    print(f"\n{'='*80}")
    print(f"Question: {q_data['question']}")
    print(f"\nRéponse attendue: {q_data['expected_answer']}")
    print(f"\nRéponse générée:\n{result['response']}")
    print(f"\nSources: {', '.join(f'Article {p['article']}' for p in result['passages'])}")
    
    # Noter manuellement
    exactitude = int(input("Exactitude (0-5): "))
    completude = int(input("Complétude (0-5): "))
    citations = int(input("Citations (0-5): "))
    
    q_data["eval"] = {
        "exactitude": exactitude,
        "completude": completude,
        "citations": citations
    }

# Sauvegarder évaluations
with open("data/evaluation/manual_eval_20_results.jsonl", "w") as f:
    for q in questions:
        f.write(json.dumps(q, ensure_ascii=False) + "\n")
```

**Test 2.3.5 : Statistiques de l'évaluation manuelle**
```python
scores = [q["eval"] for q in questions]
avg_exactitude = sum(s["exactitude"] for s in scores) / len(scores)
avg_completude = sum(s["completude"] for s in scores) / len(scores)
avg_citations = sum(s["citations"] for s in scores) / len(scores)

print(f"Exactitude moyenne: {avg_exactitude:.2f}/5")
print(f"Complétude moyenne: {avg_completude:.2f}/5")
print(f"Citations moyenne: {avg_citations:.2f}/5")
```

**Critères de validation Étape 2.3** ✅
- [ ] Pipeline bout-en-bout fonctionne
- [ ] Script CLI utilisable
- [ ] Temps < 5s par question
- [ ] Évaluation manuelle : scores > 3.5/5
- [ ] Notebook de démo créé

**📊 Bilan Phase 2 : RAG simple (Approche A) opérationnel**
- Pipeline testé sur 20 questions
- Temps < 5s
- Qualité acceptable (baseline)
- Prêt pour comparaison avec autres approches

---

# PHASE 3 : QUESTIONS D'ÉVALUATION - 1 semaine

## Étape 3.1 : 30 questions de développement ⏰ 2 jours

### Objectif
Créer 30 questions manuellement pour tester pendant le développement.

### Format des questions
```json
{
  "id": "dev_001",
  "question": "Qu'est-ce que la résidence habituelle en Tunisie ?",
  "type": "simple",  // simple, multi_passage, temporelle, abroge, hors_corpus
  "expected_articles": ["2"],
  "expected_answer": "Sont considérés comme ayant une résidence habituelle...",
  "answerable": true,  // false si hors corpus
  "difficulty": "easy"  // easy, medium, hard
}
```

### Répartition des 30 questions
- 20 questions **dans le corpus** :
  - 10 simples (1 article suffit)
  - 5 multi-passages (plusieurs articles nécessaires)
  - 3 temporelles (dates d'application)
  - 2 sur articles abrogés
- 10 questions **hors corpus** (pièges) :
  - 5 sur TVA, douane, autre fiscalité
  - 5 proches du domaine mais pas dans le code

### Processus de création

**Jour 1 : Rédaction des questions**
1. Lire le Code IRPP/IS (fichier JSONL ou PDF)
2. Identifier les thèmes clés (résidence, chef de famille, taux IR, etc.)
3. Rédiger 20 questions répondables
4. Rédiger 10 questions pièges

**Jour 2 : Annotation**
1. Pour chaque question répondable :
   - Lire les articles pertinents
   - Rédiger la réponse attendue
   - Lister les articles sources
2. Tester chaque question avec le pipeline
3. Ajuster si nécessaire

### Livrables

Fichier `data/evaluation/dev_questions.jsonl` (30 lignes)

### Tests à réaliser

**Test 3.1.1 : Format valide**
```python
import json
with open("data/evaluation/dev_questions.jsonl") as f:
    questions = [json.loads(line) for line in f]

assert len(questions) == 30
for q in questions:
    assert "id" in q
    assert "question" in q
    assert "answerable" in q
    assert "type" in q
```

**Test 3.1.2 : Répartition correcte**
```python
types = [q["type"] for q in questions]
print(f"Simples: {types.count('simple')}")
print(f"Multi-passages: {types.count('multi_passage')}")
print(f"Temporelles: {types.count('temporelle')}")
print(f"Hors corpus: {types.count('hors_corpus')}")

answerable = sum(1 for q in questions if q["answerable"])
print(f"Répondables: {answerable}/30")
print(f"Hors corpus: {30-answerable}/30")
```

**Test 3.1.3 : Test avec pipeline**
```python
pipeline = RAGPipeline()

for q in questions[:5]:  # Tester les 5 premières
    result = pipeline.run(q["question"])
    print(f"\nQ: {q['question']}")
    print(f"Attendu: {q['expected_answer'][:100]}...")
    print(f"Généré: {result['response'][:100]}...")
```

**Critères de validation Étape 3.1** ✅
- [ ] 30 questions créées
- [ ] Répartition 20 répondables / 10 pièges
- [ ] Types variés
- [ ] Format JSON valide
- [ ] Testées avec pipeline

---

## Étape 3.2 : 50 questions de calibration ⏰ 2 jours

### Objectif
Créer 50 questions pour calibrer le seuil d'abstention.

### Même processus que 3.1

Fichier `data/evaluation/calibration_questions.jsonl` (50 lignes)

Répartition :
- 35 répondables (70%)
- 15 hors corpus (30%)

---

## Étape 3.3 : 100-150 questions de test ⏰ 3 jours

### Objectif
Créer le jeu de test final (JAMAIS vu pendant développement).

Fichier `data/evaluation/test_questions.jsonl` (100-150 lignes)

Répartition :
- 70-100 répondables (70%)
- 30-50 hors corpus (30%)

### Annotation des affirmations

Pour chaque question répondable, annoter les affirmations :

```json
{
  "id": "test_001",
  "question": "Qu'est-ce que la résidence habituelle ?",
  "expected_answer": "Sont considérés résidents: 1) ceux avec habitation principale, 2) ceux séjournant 183 jours",
  "claims": [
    {
      "text": "Avoir une habitation principale rend résident",
      "supported": true,
      "source": "article 2"
    },
    {
      "text": "Le seuil est de 183 jours",
      "supported": true,
      "source": "article 2"
    }
  ]
}
```

**Critères de validation Phase 3** ✅
- [ ] 180-230 questions au total (dev + calib + test)
- [ ] ~30% hors corpus dans chaque set
- [ ] Affirmations annotées pour test set
- [ ] Relecture par 2 personnes (au moins 30%)
- [ ] Fichiers JSONL valides

---

# PHASE 4 : VÉRIFICATION NLI - 1 semaine

## Étape 4.1 : Extraction d'affirmations ⏰ 2 jours

### Objectif
Découper une réponse en affirmations atomiques.

### Fichiers à créer
```
src/verification/
├── __init__.py
└── claim_extractor.py
```

### Livrables

**claim_extractor.py**
```python
class ClaimExtractor:
    def __init__(self, method="llm"):  # ou "rule_based"
        # Si method="llm", utiliser un LLM pour découper
        # Si method="rule_based", utiliser des regex
        
    def extract_claims(self, response_text: str) -> list[str]:
        """
        Découpe une réponse en affirmations atomiques.
        
        Exemple:
        Input: "Selon l'article 2, les résidents sont ceux avec 
                habitation principale ou séjournant 183 jours."
        
        Output: [
            "Les résidents sont ceux avec habitation principale",
            "Les résidents sont ceux séjournant 183 jours"
        ]
        """
```

### Tests

**Test 4.1.1 : Extraction simple**
```python
extractor = ClaimExtractor()
text = "Le taux d'IR est de 35%. Cela s'applique aux salaires."
claims = extractor.extract_claims(text)

assert len(claims) >= 2
print(claims)
```

**Test 4.1.2 : Test sur 10 réponses générées**
```python
for q in dev_questions[:10]:
    result = pipeline.run(q["question"])
    claims = extractor.extract_claims(result["response"])
    print(f"\nQuestion: {q['question']}")
    print(f"Affirmations extraites ({len(claims)}):")
    for i, claim in enumerate(claims, 1):
        print(f"  {i}. {claim}")
```

**Test 4.1.3 : Validation manuelle**
Pour 20 réponses, vérifier manuellement que :
- Toutes les affirmations importantes sont extraites
- Pas d'affirmations redondantes
- Affirmations atomiques (1 fait par affirmation)

**Critères de validation Étape 4.1** ✅
- [ ] Extrait les affirmations d'une réponse
- [ ] Testé sur 20 réponses
- [ ] Validation manuelle satisfaisante

---

## Étape 4.2 : Modèle NLI ⏰ 1 jour

### Objectif
Charger et tester le modèle mDeBERTa-v3 pour NLI.

### Fichiers à créer
```
src/verification/
└── nli_model.py
```

### Livrables

**nli_model.py**
```python
class NLIModel:
    def __init__(self, model_name="MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"):
        # Charger modèle et tokenizer
        
    def predict(self, premise: str, hypothesis: str) -> dict:
        """
        Prédit la relation entre premise (passage source) et hypothesis (affirmation).
        
        Returns:
            {
                "label": "ENTAILMENT" | "NEUTRAL" | "CONTRADICTION",
                "scores": {"entailment": 0.92, "neutral": 0.05, "contradiction": 0.03}
            }
        """
```

### Tests

**Test 4.2.1 : Modèle charge**
```python
from src.verification.nli_model import NLIModel
nli = NLIModel()
print("Modèle NLI chargé")
```

**Test 4.2.2 : Prédiction ENTAILMENT**
```python
premise = "Sont considérés comme ayant une résidence habituelle en Tunisie les personnes qui y disposent d'une habitation principale."
hypothesis = "Avoir une habitation principale en Tunisie confère la résidence habituelle."

result = nli.predict(premise, hypothesis)
print(result)
assert result["label"] == "ENTAILMENT"
assert result["scores"]["entailment"] > 0.8
```

**Test 4.2.3 : Prédiction CONTRADICTION**
```python
premise = "Le taux d'IR est de 35%."
hypothesis = "Le taux d'IR est de 25%."

result = nli.predict(premise, hypothesis)
assert result["label"] == "CONTRADICTION"
```

**Test 4.2.4 : Prédiction NEUTRAL**
```python
premise = "Selon l'article 2, les résidents..."
hypothesis = "Le taux de TVA est de 19%."

result = nli.predict(premise, hypothesis)
assert result["label"] == "NEUTRAL"
```

**Critères de validation Étape 4.2** ✅
- [ ] Modèle charge correctement
- [ ] Prédictions cohérentes sur exemples simples
- [ ] Temps < 1s par paire premise-hypothesis

---

## Étape 4.3 : Vérification affirmation par affirmation ⏰ 2 jours

### Objectif
Vérifier chaque affirmation contre les passages sources.

### Fichiers à créer
```
src/verification/
└── nli_verifier.py
```

### Livrables

**nli_verifier.py**
```python
class NLIVerifier:
    def __init__(self, nli_model, threshold=0.5):
        self.nli = nli_model
        self.threshold = threshold
        
    def verify_claim(
        self, 
        claim: str, 
        passages: list[dict]
    ) -> dict:
        """
        Vérifie une affirmation contre tous les passages.
        """
        scores = []
        for passage in passages:
            result = self.nli.predict(passage["texte"], claim)
            scores.append({
                "passage_id": passage["id"],
                "article": passage["article"],
                "label": result["label"],
                "entailment_score": result["scores"]["entailment"]
            })
        
        # Meilleur score
        best = max(scores, key=lambda x: x["entailment_score"])
        
        return {
            "claim": claim,
            "supported": best["entailment_score"] > self.threshold,
            "best_score": best["entailment_score"],
            "best_passage": best,
            "all_scores": scores
        }
    
    def verify_response(
        self, 
        response: str, 
        passages: list[dict],
        claim_extractor: ClaimExtractor
    ) -> dict:
        """
        Vérifie toutes les affirmations d'une réponse.
        """
        claims = claim_extractor.extract_claims(response)
        
        results = []
        for claim in claims:
            verif = self.verify_claim(claim, passages)
            results.append(verif)
        
        all_supported = all(r["supported"] for r in results)
        support_rate = sum(r["supported"] for r in results) / len(results) if results else 0
        
        return {
            "claims": results,
            "all_supported": all_supported,
            "support_rate": support_rate,
            "nb_claims": len(claims)
        }
```

### Tests

**Test 4.3.1 : Vérification d'une affirmation**
```python
verifier = NLIVerifier(nli_model, threshold=0.5)

claim = "Avoir une habitation principale en Tunisie confère la résidence."
passages = retriever.search("résidence habituelle", top_k=5)

result = verifier.verify_claim(claim, passages)

print(f"Affirmation: {claim}")
print(f"Supportée: {result['supported']}")
print(f"Meilleur score: {result['best_score']:.3f}")
print(f"Meilleure source: Article {result['best_passage']['article']}")
```

**Test 4.3.2 : Vérification d'une réponse complète**
```python
question = "Qu'est-ce que la résidence habituelle ?"
result_rag = pipeline.run(question)

verif = verifier.verify_response(
    result_rag["response"],
    result_rag["passages"],
    claim_extractor
)

print(f"\nRéponse: {result_rag['response']}")
print(f"\nAffirmations: {verif['nb_claims']}")
print(f"Toutes supportées: {verif['all_supported']}")
print(f"Taux de support: {verif['support_rate']:.1%}")

for i, claim_result in enumerate(verif['claims'], 1):
    print(f"\n{i}. {claim_result['claim']}")
    print(f"   Supportée: {claim_result['supported']} (score: {claim_result['best_score']:.3f})")
```

**Test 4.3.3 : Test sur 20 questions**
```python
for q in dev_questions[:20]:
    result_rag = pipeline.run(q["question"])
    verif = verifier.verify_response(
        result_rag["response"],
        result_rag["passages"],
        claim_extractor
    )
    
    print(f"\nQ: {q['question']}")
    print(f"  Claims: {verif['nb_claims']}, supportées: {verif['support_rate']:.0%}")
```

**Test 4.3.4 : Optimisation du seuil**
```python
# Tester différents seuils sur les questions DEV avec annotations
for threshold in [0.3, 0.5, 0.7, 0.9]:
    verifier.threshold = threshold
    
    # Calculer précision et rappel
    # (nécessite annotations manuelles)
```

**Critères de validation Étape 4.3** ✅
- [ ] Vérification fonctionne affirmation par affirmation
- [ ] Testé sur 20 questions
- [ ] Seuil optimal identifié (~0.5-0.7)
- [ ] Temps < 2s pour vérifier une réponse

---

## Étape 4.4 : Règles de contrôle (nombres, dates) ⏰ 1 jour

### Objectif
Vérifier spécifiquement les nombres, pourcentages et dates.

### Fichiers à créer
```
src/verification/
└── number_checker.py
```

### Livrables

**number_checker.py**
```python
class NumberChecker:
    def __init__(self):
        # Regex pour nombres, %, dates
        
    def extract_numbers(self, text: str) -> list[dict]:
        """Extrait tous les nombres, %, dates d'un texte."""
        return [
            {"value": "35%", "type": "percentage", "position": 42},
            {"value": "183", "type": "number", "position": 65},
        ]
    
    def verify_numbers(
        self, 
        response: str, 
        passages: list[dict]
    ) -> dict:
        """
        Vérifie que chaque nombre de la réponse apparaît dans les passages.
        """
        response_numbers = self.extract_numbers(response)
        passage_numbers = []
        for p in passages:
            passage_numbers.extend(self.extract_numbers(p["texte"]))
        
        verified = []
        for rn in response_numbers:
            found = any(rn["value"] == pn["value"] for pn in passage_numbers)
            verified.append({
                "value": rn["value"],
                "type": rn["type"],
                "found_in_sources": found
            })
        
        return {
            "numbers": verified,
            "all_verified": all(v["found_in_sources"] for v in verified)
        }
```

### Tests

**Test 4.4.1 : Extraction nombres**
```python
checker = NumberChecker()
text = "Le taux est de 35% et le seuil de 183 jours."
numbers = checker.extract_numbers(text)

assert len(numbers) == 2
assert any(n["value"] == "35%" for n in numbers)
assert any(n["value"] == "183" for n in numbers)
```

**Test 4.4.2 : Vérification nombres**
```python
question = "Quel est le seuil de jours pour la résidence ?"
result = pipeline.run(question)

check = checker.verify_numbers(result["response"], result["passages"])

print(f"Nombres dans la réponse: {check['numbers']}")
print(f"Tous vérifiés: {check['all_verified']}")
```

**Critères de validation Étape 4.4** ✅
- [ ] Extrait nombres, %, dates
- [ ] Vérifie présence dans sources
- [ ] Testé sur 10 questions avec chiffres

**📊 Bilan Phase 4 : Vérification NLI opérationnelle (Approche C)**
- Extraction affirmations OK
- Modèle NLI OK
- Vérification complète OK
- Contrôle nombres OK

---

# PHASE 5 : APPROCHES AVANCÉES - 5 jours

## Étape 5.1 : Score de confiance du générateur (Approche B) ⏰ 1 jour

### Objectif
Calculer un score de confiance basé sur le générateur.

### Méthodes possibles
1. **Probabilités token-level** (si API le fournit)
2. **Génération multiple** : générer 3 réponses, mesurer cohérence
3. **Self-consistency** : poser la question différemment

### Livrables

**src/generation/confidence.py**
```python
class ConfidenceScorer:
    def __init__(self, generator):
        self.generator = generator
        
    def score_confidence(
        self, 
        question: str, 
        passages: list[dict],
        method="multiple_generation",
        n=3
    ) -> dict:
        """
        Calcule score de confiance.
        """
        if method == "multiple_generation":
            # Générer n réponses
            responses = []
            for i in range(n):
                result = self.generator.generate(question, passages)
                responses.append(result["response"])
            
            # Calculer similarité entre réponses
            # (utiliser embeddings ou BLEU)
            similarity = self._compute_similarity(responses)
            
            return {
                "confidence_score": similarity,
                "responses": responses,
                "method": "multiple_generation"
            }
```

### Tests

**Test 5.1.1 : Score de confiance**
```python
scorer = ConfidenceScorer(generator)

question = "Qu'est-ce que la résidence habituelle ?"
passages = retriever.search(question, top_k=5)

confidence = scorer.score_confidence(question, passages, n=3)

print(f"Score de confiance: {confidence['confidence_score']:.3f}")
print(f"\nRéponse 1: {confidence['responses'][0][:100]}...")
print(f"\nRéponse 2: {confidence['responses'][1][:100]}...")
```

**Test 5.1.2 : Corrélation avec exactitude**
Pour 30 questions DEV, calculer :
- Score de confiance
- Exactitude (évaluation manuelle)
- Corrélation entre les deux

**Critères de validation Étape 5.1** ✅
- [ ] Score de confiance calculable
- [ ] Corrélation > 0.5 avec exactitude
- [ ] Temps acceptable (< 10s pour n=3)

---

## Étape 5.2 : Pipeline avec NLI (Approche C) ⏰ 1 jour

### Objectif
Intégrer vérification NLI dans le pipeline avec abstention.

### Livrables

**Modifier src/pipeline.py**
```python
class RAGPipeline:
    def run(
        self, 
        question: str,
        approach="rag_simple",  # "rag_simple", "nli", "confidence", "combined"
        abstention_threshold=None
    ) -> dict:
        # Retrieval
        passages = self.retriever.search(question)
        
        # Génération
        result = self.generator.generate(question, passages)
        
        output = {
            "question": question,
            "response": result["response"],
            "passages": passages,
            "approach": approach,
            "answered": True  # Par défaut
        }
        
        if approach == "nli":
            # Vérification NLI
            verif = self.nli_verifier.verify_response(
                result["response"],
                passages,
                self.claim_extractor
            )
            
            output["verification"] = verif
            
            # Abstention si pas toutes supportées
            if abstention_threshold and verif["support_rate"] < abstention_threshold:
                output["answered"] = False
                output["response"] = "Je ne peux pas répondre avec certitude basé sur les sources disponibles."
        
        return output
```

### Tests

**Test 5.2.1 : Approche C sans abstention**
```python
result = pipeline.run(question, approach="nli")
print(f"Support rate: {result['verification']['support_rate']:.1%}")
```

**Test 5.2.2 : Approche C avec abstention**
```python
result = pipeline.run(question, approach="nli", abstention_threshold=0.8)
print(f"Répondu: {result['answered']}")
if not result['answered']:
    print("ABSTENTION")
```

**Test 5.2.3 : Test sur 30 questions DEV**
```python
for threshold in [0.5, 0.7, 0.9]:
    answered = 0
    correct = 0
    
    for q in dev_questions:
        result = pipeline.run(q["question"], approach="nli", abstention_threshold=threshold)
        
        if result["answered"]:
            answered += 1
            # Évaluer si correct (manuel)
    
    coverage = answered / len(dev_questions)
    print(f"Seuil {threshold}: Couverture {coverage:.1%}")
```

---

## Étape 5.3 : Combinaison + abstention calibrée (Approche D) ⏰ 2 jours

### Objectif
Combiner score confiance + NLI et calibrer seuil d'abstention.

### Livrables

**Modifier src/pipeline.py**
```python
if approach == "combined":
    # Score de confiance
    confidence = self.confidence_scorer.score_confidence(question, passages)
    
    # Vérification NLI
    verif = self.nli_verifier.verify_response(...)
    
    # Score combiné
    combined_score = 0.5 * confidence["confidence_score"] + 0.5 * verif["support_rate"]
    
    output["confidence"] = confidence
    output["verification"] = verif
    output["combined_score"] = combined_score
    
    # Abstention
    if abstention_threshold and combined_score < abstention_threshold:
        output["answered"] = False
```

### Calibration du seuil

Sur les 50 questions de calibration :
1. Calculer combined_score pour chaque question
2. Évaluer manuellement exactitude
3. Trouver le seuil optimal (maximize accuracy à couverture donnée)

```python
# scripts/calibrate_threshold.py
def calibrate(calibration_questions, target_coverage=0.7):
    # Calculer scores
    scores = []
    for q in calibration_questions:
        result = pipeline.run(q["question"], approach="combined")
        scores.append({
            "question_id": q["id"],
            "combined_score": result["combined_score"],
            "correct": evaluate_manually(result, q)
        })
    
    # Trier par score
    scores.sort(key=lambda x: x["combined_score"], reverse=True)
    
    # Trouver seuil pour target_coverage
    cutoff_idx = int(len(scores) * target_coverage)
    threshold = scores[cutoff_idx]["combined_score"]
    
    # Calculer taux d'erreur
    top_answers = scores[:cutoff_idx]
    error_rate = 1 - sum(a["correct"] for a in top_answers) / len(top_answers)
    
    return {
        "threshold": threshold,
        "coverage": target_coverage,
        "error_rate": error_rate
    }
```

### Tests

**Test 5.3.1 : Calibration**
```bash
python scripts/calibrate_threshold.py
```
**Attendu** :
```
Calibration sur 50 questions
Target coverage: 70%
Optimal threshold: 0.65
Error rate: 4.2%
```

**Test 5.3.2 : Validation sur DEV**
```python
threshold = 0.65  # Du calibration
for q in dev_questions:
    result = pipeline.run(q["question"], approach="combined", abstention_threshold=threshold)
    # Évaluer
```

---

## Étape 5.4 : Comparaison des 4 approches ⏰ 1 jour

### Objectif
Comparer A, B, C, D sur le jeu de TEST (jamais vu avant).

### Script d'évaluation

**scripts/evaluate_approaches.py**
```python
def evaluate_all_approaches(test_questions, threshold_b, threshold_c, threshold_d):
    results = {
        "rag_simple": [],
        "confidence": [],
        "nli": [],
        "combined": []
    }
    
    for q in test_questions:
        for approach in ["rag_simple", "confidence", "nli", "combined"]:
            threshold = None
            if approach == "confidence":
                threshold = threshold_b
            elif approach == "nli":
                threshold = threshold_c
            elif approach == "combined":
                threshold = threshold_d
            
            result = pipeline.run(q["question"], approach=approach, abstention_threshold=threshold)
            
            # Évaluation manuelle ou automatique si annotations disponibles
            evaluation = evaluate_result(result, q)
            
            results[approach].append({
                "question_id": q["id"],
                "answered": result["answered"],
                "correct": evaluation["correct"],
                "time": result["timings"]["total"]
            })
    
    return results

def compute_metrics(results):
    for approach, res in results.items():
        answered = sum(r["answered"] for r in res)
        coverage = answered / len(res)
        
        correct_among_answered = sum(r["correct"] for r in res if r["answered"])
        error_rate = 1 - (correct_among_answered / answered) if answered > 0 else 0
        
        avg_time = sum(r["time"] for r in res) / len(res)
        
        print(f"\n{approach.upper()}")
        print(f"  Coverage: {coverage:.1%}")
        print(f"  Error rate: {error_rate:.1%}")
        print(f"  Avg time: {avg_time:.2f}s")
```

### Tests

**Test 5.4.1 : Évaluation complète**
```bash
python scripts/evaluate_approaches.py --test-file data/evaluation/test_questions.jsonl
```

**Test 5.4.2 : Génération des courbes risque-couverture**
```python
# Pour chaque approche, varier le seuil et tracer courbe
import matplotlib.pyplot as plt

for approach in ["confidence", "nli", "combined"]:
    coverages = []
    error_rates = []
    
    for threshold in np.arange(0, 1, 0.1):
        metrics = evaluate_with_threshold(approach, threshold)
        coverages.append(metrics["coverage"])
        error_rates.append(metrics["error_rate"])
    
    plt.plot(coverages, error_rates, label=approach)

plt.xlabel("Coverage")
plt.ylabel("Error rate")
plt.title("Risk-Coverage curves")
plt.legend()
plt.savefig("results/risk_coverage_curves.png")
```

**Critères de validation Étape 5.4** ✅
- [ ] 4 approches évaluées sur test set
- [ ] Tableau de comparaison généré
- [ ] Courbes risque-couverture créées
- [ ] Résultats sauvegardés

**📊 Bilan Phase 5 : Comparaison complète des approches**
- Approches A, B, C, D implémentées
- Évaluation sur 100-150 questions test
- Résultats statistiques
- Visualisations

---

# PHASE 6 : INTERFACE - 3 jours

## Étape 6.1 : API FastAPI ⏰ 1 jour

### Objectif
Exposer le pipeline via une API REST.

### Fichiers à créer
```
src/app/
├── __init__.py
├── api.py
└── models.py  # Pydantic models
```

### Livrables

**api.py**
```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Assistant Fiscal Tunisien")

# Charger pipeline au démarrage
pipeline = RAGPipeline()

class QueryRequest(BaseModel):
    question: str
    approach: str = "combined"
    edition: str = "2026"
    top_k: int = 5

class QueryResponse(BaseModel):
    question: str
    answered: bool
    response: str
    passages: list[dict]
    confidence: float
    verification: dict
    timings: dict

@app.post("/api/query", response_model=QueryResponse)
def query(request: QueryRequest):
    result = pipeline.run(
        request.question,
        approach=request.approach,
        filters={"edition": request.edition}
    )
    return result

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.get("/api/stats")
def stats():
    # Statistiques du corpus
    return {"nb_passages": 150, "nb_articles": 100}
```

### Tests

**Test 6.1.1 : Lancement API**
```bash
uvicorn src.app.api:app --reload
```

**Test 6.1.2 : Requête curl**
```bash
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"question": "Qu'\''est-ce que la résidence habituelle ?"}'
```

**Test 6.1.3 : Test avec Python**
```python
import requests

response = requests.post(
    "http://localhost:8000/api/query",
    json={"question": "Qu'est-ce que la résidence habituelle ?"}
)

print(response.json())
```

---

## Étape 6.2 : Interface Streamlit ⏰ 2 jours

### Objectif
Interface utilisateur web pour interagir avec l'assistant.

### Fichiers à créer
```
src/app/
└── ui.py
```

### Livrables

**ui.py** (structure de base)
```python
import streamlit as st
import requests

st.set_page_config(page_title="Assistant Fiscal Tunisien", layout="wide")

st.title("🏦 Assistant Réglementaire Fiscal Tunisien")

# Sidebar
with st.sidebar:
    st.header("Configuration")
    approach = st.selectbox("Approche", ["combined", "nli", "confidence", "rag_simple"])
    edition = st.selectbox("Édition", ["2026", "2027"])
    top_k = st.slider("Nombre de passages", 1, 10, 5)

# Zone de question
question = st.text_input("Posez votre question")

if st.button("Rechercher"):
    with st.spinner("Recherche en cours..."):
        response = requests.post(
            "http://localhost:8000/api/query",
            json={
                "question": question,
                "approach": approach,
                "edition": edition,
                "top_k": top_k
            }
        )
        
        result = response.json()
        
        # Affichage réponse
        if result["answered"]:
            st.success("Réponse trouvée")
            st.write(result["response"])
            
            # Score de confiance
            st.metric("Confiance", f"{result['confidence']:.1%}")
            
            # Sources
            st.subheader("Sources")
            for i, passage in enumerate(result["passages"], 1):
                with st.expander(f"Article {passage['article']}, page {passage['page_debut']}"):
                    st.write(passage["texte"])
            
            # Vérification
            if "verification" in result:
                st.subheader("Vérification des affirmations")
                for claim in result["verification"]["claims"]:
                    icon = "✓" if claim["supported"] else "✗"
                    st.write(f"{icon} {claim['claim']}")
        else:
            st.warning("ABSTENTION : Je ne peux pas répondre avec certitude.")
        
        # Timings
        st.caption(f"Temps : {result['timings']['total']:.2f}s")
```

### Tests

**Test 6.2.1 : Lancement interface**
```bash
streamlit run src/app/ui.py
```

**Test 6.2.2 : Test interactif**
- Poser 5 questions différentes
- Tester les 4 approches
- Vérifier l'affichage des sources
- Vérifier l'affichage de la vérification NLI

**Critères de validation Étape 6.2** ✅
- [ ] Interface fonctionne
- [ ] Affiche réponse et sources
- [ ] Affiche vérification NLI
- [ ] Design clair et utilisable

---

## Étape 6.3 : Démonstration ajout nouveau PDF ⏰ 1 jour (préparation soutenance)

### Objectif
Préparer une démo pour montrer l'ajout d'une nouvelle édition.

### Scénario de démo

1. **Créer un PDF simulé "édition 2027"**
   - Prendre quelques pages du PDF 2026
   - Modifier un article (ex: changer un taux)
   - Sauvegarder comme code_irpp_is_2027.pdf

2. **Script de démo**
```bash
# 1. Extraire texte
python scripts/extract_pdf.py data/raw/code_irpp_is/2027/code_irpp_is_2027.pdf \
  --output data/raw/code_irpp_is/2027/code_irpp_is_2027.txt

# 2. Parser
python src/ingestion/parse_code.py \
  data/raw/code_irpp_is/2027/code_irpp_is_2027.txt \
  data/processed/code_irpp_is_2027.jsonl \
  --document-id code_irpp_is \
  --edition 2027

# 3. Indexer
python scripts/index_corpus.py data/processed/code_irpp_is_2027.jsonl

# 4. Tester
python scripts/query.py "Quel est le taux d'IR sur les salaires en 2027 ?" --edition 2027
```

3. **Comparaison 2026 vs 2027**
```python
# Script de comparaison
result_2026 = pipeline.run("Quel est le taux ?", filters={"edition": "2026"})
result_2027 = pipeline.run("Quel est le taux ?", filters={"edition": "2027"})

print("2026:", result_2026["response"])
print("2027:", result_2027["response"])
```

**Critères de validation Étape 6.3** ✅
- [ ] PDF 2027 simulé créé
- [ ] Script d'ajout fonctionne
- [ ] Requêtes filtrées par édition
- [ ] Comparaison 2026/2027 visible
- [ ] Démo prête pour soutenance

---

# PHASE 7 : RAPPORT ET SOUTENANCE - 1 semaine

## Étape 7.1 : Analyse des résultats ⏰ 2 jours

### Livrables

1. **Tableau de comparaison des approches**
2. **Courbes risque-couverture**
3. **Analyse des erreurs** (catégories, causes)
4. **Statistiques détaillées**

---

## Étape 7.2 : Rédaction rapport + préparation soutenance ⏰ 5 jours

### Livrables

1. **Rapport final** (15-25 pages)
2. **Slides de soutenance** (15-20 slides)
3. **Script de démo testé 10 fois**
4. **Réponses aux questions prévisibles du jury**

---

# 📊 RÉCAPITULATIF GLOBAL

## Durée totale estimée : 6-7 semaines

| Phase | Durée | Livrables clés | Tests de validation |
|-------|-------|----------------|---------------------|
| 1. Retrieval | 1 sem | Indexation, recherche hybride, reranking | Recall@5 > 85%, MRR > 0.7 |
| 2. Génération | 5 j | Pipeline RAG simple (Approche A) | 20 questions testées, scores > 3.5/5 |
| 3. Questions | 1 sem | 180-230 questions annotées | 3 sets (dev/calib/test) |
| 4. NLI | 1 sem | Vérification affirmation par affirmation | Fonctionne sur 20 questions |
| 5. Approches | 5 j | Comparaison A/B/C/D | Évaluation sur test set |
| 6. Interface | 3 j | API + Streamlit + démo ajout PDF | Interface utilisable |
| 7. Rapport | 1 sem | Document final + slides | Soutenance prête |

## Critères de succès globaux

- [ ] Corpus indexé et interrogeable
- [ ] 4 approches implémentées et comparées
- [ ] Jeu de test évalué (100-150 questions)
- [ ] Courbes risque-couverture générées
- [ ] Interface de démonstration fonctionnelle
- [ ] Démo ajout nouveau PDF prête
- [ ] Rapport complet rédigé
- [ ] Soutenance préparée avec démo live

## Points de contrôle hebdomadaires

**Semaine 1** : Retrieval complet et testé  
**Semaine 2** : RAG simple + 30 questions dev  
**Semaine 3** : NLI + 100 questions calib/test  
**Semaine 4** : Approches B/C/D + évaluation  
**Semaine 5** : Interface + analyse résultats  
**Semaine 6** : Rapport et préparation soutenance  

---

## Prochaine étape immédiate

**Commencer par Phase 1, Étape 1.1 : Indexation simple**

Voulez-vous que je crée les fichiers pour l'Étape 1.1 ?

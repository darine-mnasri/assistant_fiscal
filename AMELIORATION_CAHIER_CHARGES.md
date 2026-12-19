# Améliorations du Cahier des Charges - Extensibilité Multi-Documents

## Contexte
Le cahier des charges actuel se concentre sur le Code IRPP/IS édition 2026. Cette section précise comment l'application peut évoluer pour gérer plusieurs types de documents réglementaires.

---

## 3.1 Périmètre étendu - Stratégie multi-documents

### Version 1 : Mono-corpus avec versioning (ACTUEL)

**Inclus :**
- Code IRPP/IS, édition 2026, format structuré (chapitres/sections/articles)
- Support natif pour éditions futures (2027, 2028...) du même document
- Même parseur, même structure de métadonnées

**Architecture :**
```
data/
  raw/
    code_irpp_is/
      2026/code_irpp_is_2026.pdf
      2027/code_irpp_is_2027.pdf  ← Ajout futur simple
  processed/
    code_irpp_is_2026.jsonl
    code_irpp_is_2027.jsonl
```

**Indexation Qdrant :**
- Tous les documents dans la même collection
- Filtrage par métadonnées : `document_id` et `edition`
- Requête : "Quelle est la règle en 2027 ?" → filtre `edition=2027`

**Avantages :**
- Simple à implémenter
- Cohérence garantie
- Comparaison entre éditions facile

---

### Version 2 : Multi-corpus homogène (EXTENSION FACILE)

**Nouveaux documents supportés :**
- Code des droits d'enregistrement et de timbre
- Code des procédures fiscales
- Autres codes fiscaux tunisiens avec structure similaire (articles numérotés)

**Modifications nécessaires :**
1. **Configuration par type de document** (`config/documents.yaml`) :
   ```yaml
   documents:
     code_irpp_is:
       type: code_fiscal_tunisien
       parser: article_structure
       structure: [chapitre, section, sous_section, article]
       suffixes: [bis, ter, quater, quinquies, sexies, septies]
       
     code_enregistrement:
       type: code_fiscal_tunisien
       parser: article_structure  # Même parseur
       structure: [titre, chapitre, article]
       suffixes: [bis, ter, quater]
   ```

2. **Parser paramétrable** : 
   - Regex configurables par document
   - Hiérarchie adaptable (titre/chapitre/section...)
   - Suffixes configurables

3. **Métadonnées enrichies** :
   ```json
   {
     "document_id": "code_enregistrement",
     "document_type": "code_fiscal_tunisien",
     "edition": "2026",
     "titre": "Titre I",
     "chapitre": "Chapitre II",
     "article": "15 bis"
   }
   ```

**Indexation :**
- Collection unique Qdrant avec filtres multiples
- OU collections séparées par document_type (selon volume)

---

### Version 3 : Multi-corpus hétérogène (EXTENSION COMPLEXE)

**Nouveaux types de documents :**
- Notes et circulaires de la DGI (non structurées, format libre)
- Conventions fiscales internationales (structure bilatérale)
- Doctrine administrative (FAQ, réponses à des questions)
- Jurisprudence (décisions de tribunaux)

**Modifications nécessaires :**

1. **Architecture modulaire de parsing** :
   ```python
   src/ingestion/
     base_parser.py          # Classe abstraite
     parsers/
       article_parser.py     # Pour codes structurés
       circular_parser.py    # Pour circulaires
       convention_parser.py  # Pour conventions
       freeform_parser.py    # Pour docs non structurés
   ```

2. **Usine de parseurs** :
   ```python
   def get_parser(document_type: str):
       parsers = {
           'code_fiscal_tunisien': ArticleParser,
           'circulaire': CircularParser,
           'convention': ConventionParser,
           'doctrine': FreeformParser,
       }
       return parsers[document_type]()
   ```

3. **Métadonnées génériques + spécifiques** :
   ```json
   {
     "id": "...",
     "document_id": "circulaire_dgi",
     "document_type": "circulaire",
     "edition": "2024",
     "date_publication": "2024-03-15",
     "numero": "24/2024",
     "sujet": "Traitement fiscal des cryptomonnaies",
     
     // Métadonnées spécifiques au type
     "metadata_type_specific": {
       "emetteur": "Direction Générale des Impôts",
       "destinataires": ["Receveurs", "Contrôleurs"]
     },
     
     "texte": "...",
     "chemin": "Circulaire 24/2024 > Section 2 > Paragraphe 3"
   }
   ```

4. **Interface d'ingestion unifiée** :
   ```bash
   python ingest.py add \
     --file circulaire_24_2024.pdf \
     --type circulaire \
     --metadata '{"numero": "24/2024", "date": "2024-03-15"}'
   ```

---

## 4. Exigences fonctionnelles - Mise à jour

### Ajout de nouvelles exigences :

| Code | Exigence | Priorité | Version |
|------|----------|----------|---------|
| **EF11** | Ajouter une nouvelle édition du même document sans modifier le code | Obligatoire | V1 ✅ |
| **EF11.1** | Ajouter un nouveau document de même type (autre code fiscal) via configuration | Souhaitable | V2 |
| **EF11.2** | Supporter différents types de documents avec parseurs dédiés | Optionnel | V3 |
| **EF13** | Interface CLI pour ingestion de nouveaux documents | Souhaitable | V2 |
| **EF14** | Comparaison automatique entre éditions (détection des modifications) | Souhaitable | V2 |
| **EF15** | Filtrage par type de document dans les requêtes utilisateur | Obligatoire (si V2+) | V2 |

---

## 5. Architecture - Stratégie d'indexation

### Option A : Collection unique (RECOMMANDÉ pour V1-V2)

**Structure Qdrant :**
```python
collection_name = "corpus_fiscal_tunisien"

# Filtres possibles
filters = {
    "document_id": ["code_irpp_is", "code_enregistrement"],
    "edition": ["2026", "2027"],
    "document_type": ["code_fiscal_tunisien"],
    "statut": ["en_vigueur", "abroge"]
}
```

**Avantages :**
- Recherche cross-documents naturelle
- Gestion simplifiée
- Comparaison entre documents facile

**Limites :**
- Si volumes très différents (ex: 1M passages pour jurisprudence), peut déséquilibrer

---

### Option B : Collections par type de document (pour V3)

**Structure Qdrant :**
```python
collections = {
    "codes_fiscaux": ["code_irpp_is", "code_enregistrement"],
    "circulaires": ["circulaire_dgi"],
    "conventions": ["conventions_internationales"],
    "jurisprudence": ["decisions_tribunaux"]
}
```

**Avantages :**
- Isolation des données
- Optimisation spécifique par type
- Performances meilleures si volumes très différents

**Limites :**
- Recherche cross-collections plus complexe
- Gestion fragmentée

---

## 6. Interface utilisateur - Gestion multi-documents

### Questions typiques avec multi-documents :

| Question utilisateur | Comportement attendu |
|---------------------|---------------------|
| "Quel est le taux d'IR en 2026 ?" | Recherche dans `code_irpp_is`, édition 2026 (défaut) |
| "Quelle différence entre 2026 et 2027 ?" | Compare les deux éditions du même document |
| "Que dit la circulaire 24/2024 sur ce sujet ?" | Recherche dans `circulaire_dgi`, filtre par numéro |
| "Quelle est la règle ?" (sans précision) | Recherche dans tous les documents, indique la source de chaque résultat |

### Paramètres de requête :

```python
query_params = {
    "question": "Quel est le taux d'IR ?",
    "document_ids": ["code_irpp_is"],  # Optionnel, sinon tous
    "edition": "2026",                  # Optionnel, sinon la plus récente
    "document_types": ["code_fiscal_tunisien"],  # Optionnel
    "date_reference": "2026-01-01"      # Pour gérer les dates d'application
}
```

---

## 7. Pipeline d'ingestion - Flux recommandé

### Pour la Version 1 (actuel) :

```bash
# 1. Extraire le texte du PDF
python scripts/extract_pdf.py data/raw/code_irpp_is/2026/code_irpp_is_2026.pdf \
  --output data/raw/code_irpp_is/2026/code_irpp_is_2026.txt

# 2. Parser et créer JSONL
python src/ingestion/parse_code.py \
  data/raw/code_irpp_is/2026/code_irpp_is_2026.txt \
  data/processed/code_irpp_is_2026.jsonl \
  --document-id code_irpp_is \
  --edition 2026

# 3. Indexer dans Qdrant
python scripts/index.py data/processed/code_irpp_is_2026.jsonl
```

### Pour la Version 2 (extensible) :

```bash
# Interface unifiée
python ingest.py add \
  --file data/raw/code_enregistrement/2026/code_enr_2026.pdf \
  --document-id code_enregistrement \
  --edition 2026 \
  --type code_fiscal_tunisien \
  --config config/documents.yaml

# Avec détection automatique des modifications
python ingest.py add \
  --file data/raw/code_irpp_is/2027/code_irpp_is_2027.pdf \
  --document-id code_irpp_is \
  --edition 2027 \
  --compare-with 2026  # Compare et génère un rapport de modifications
```

---

## 8. Recommandations

### Pour votre projet actuel :

**Phase 1 - MVP (ce qui suffit maintenant) :**
1. ✅ Gardez l'architecture actuelle : un document, plusieurs éditions possibles
2. ✅ Testez avec Code IRPP/IS 2026
3. ✅ Préparez pour édition 2027 (déjà prévu dans votre code)

**Phase 2 - Extension (si besoin futur) :**
1. 🔧 Ajoutez `config/documents.yaml` pour paramétrer les documents
2. 🔧 Refactorisez `parse_code.py` pour accepter des configurations
3. 🔧 Testez avec un 2ème code fiscal tunisien

**Phase 3 - Généralisation (optionnel) :**
1. 🚀 Architecture modulaire de parseurs
2. 🚀 Interface CLI unifiée d'ingestion
3. 🚀 Support de types de documents variés

---

## 9. Décision à prendre maintenant

### Question clé : Quel est votre objectif ?

**Option A : Application spécialisée Code IRPP/IS** ✅
- Gardez l'architecture actuelle
- Simple, rapide à développer
- Ajout d'éditions futures facile
- **Recommandé si** : votre besoin est focalisé sur ce code

**Option B : Plateforme multi-codes fiscaux** 🔧
- Ajoutez la couche de configuration (`documents.yaml`)
- Parseur légèrement plus flexible
- Support de plusieurs codes avec même structure
- **Recommandé si** : vous prévoyez d'ajouter d'autres codes dans 6 mois

**Option C : Hub réglementaire générique** 🚀
- Architecture modulaire complète
- Parseurs multiples
- Plus complexe, plus long à développer
- **Recommandé si** : vous voulez une plateforme complète

---

## 10. Proposition concrète pour VOTRE cahier des charges

### Ajout à la section 3 (Périmètre) :

**Version 1 - Code IRPP/IS multi-éditions (PRIORITAIRE)**
- Code IRPP/IS, édition 2026 (corpus initial)
- Architecture prête pour éditions futures (2027, 2028...)
- Interface permettant de spécifier l'édition dans la requête
- Comparaison entre éditions (souhaitable)

**Version 2 - Extension possible (DOCUMENTÉE)**
- Architecture conçue pour accepter d'autres documents de structure similaire
- Configuration externalisée des types de documents
- Parseur paramétrable pour d'autres codes fiscaux tunisiens
- Cette extension n'est PAS développée en V1 mais l'architecture la permet

**Hors périmètre V1 :**
- Documents non structurés (circulaires, notes administratives)
- Documents avec structure radicalement différente
- Jurisprudence et doctrine administrative

### Ajout à la section 11 (EF11 modifiée) :

**EF11 : Extensibilité de l'ingestion**
- **EF11.1** : Ajouter une nouvelle édition du Code IRPP/IS (2027, 2028...) en exécutant le même script avec un nouveau PDF, sans modifier le code (Obligatoire)
- **EF11.2** : L'architecture doit permettre l'ajout futur d'autres documents fiscaux structurés (codes, recueils) via paramétrage, sans refonte majeure (Souhaitable, non implémenté en V1)
- **EF11.3** : Le système doit filtrer les recherches par `document_id` et `edition` pour éviter les mélanges (Obligatoire)

---

## Conclusion

**Réponse à votre question** : 

✅ **OUI**, votre application PEUT importer de nouveaux PDFs dans le futur ET faire l'indexation automatique.

**Mais avec nuances** :
- ✅ **Facile** : Nouveaux PDFs du Code IRPP/IS (éditions 2027, 2028...) → déjà supporté
- 🔧 **Moyen** : Autres codes fiscaux tunisiens de structure similaire → nécessite légère adaptation
- 🚀 **Complexe** : Documents de types très différents → nécessite refonte du parseur

**Ma recommandation** :
1. **Maintenant** : Concentrez-vous sur Code IRPP/IS avec architecture propre
2. **Dans le cahier des charges** : Documentez que l'extension est possible mais pas prioritaire
3. **Dans le code** : Gardez `document_id` et `edition` partout (déjà fait ✅)
4. **Plus tard** : Si besoin réel, ajoutez la couche de configuration

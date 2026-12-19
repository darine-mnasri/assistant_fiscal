"""Vérification rapide que l'Étape 1.1 est prête à être testée.

Usage: python scripts/check_step_1.1.py
"""

import sys
from pathlib import Path

def check_file_exists(filepath, description):
    """Vérifie qu'un fichier existe."""
    if Path(filepath).exists():
        print(f"  ✓ {description}")
        return True
    else:
        print(f"  ✗ MANQUANT: {description}")
        print(f"    Chemin: {filepath}")
        return False

def check_import(module_path, description):
    """Vérifie qu'un module peut être importé."""
    try:
        exec(f"import {module_path}")
        print(f"  ✓ {description}")
        return True
    except ImportError as e:
        print(f"  ✗ ERREUR: {description}")
        print(f"    {e}")
        return False

def main():
    print("="*80)
    print("VÉRIFICATION ÉTAPE 1.1 : INDEXATION QDRANT")
    print("="*80)
    
    all_ok = True
    
    # 1. Fichiers créés
    print("\n[1/4] Fichiers créés")
    files_to_check = [
        ("src/retrieval/__init__.py", "Module retrieval"),
        ("src/retrieval/embedder.py", "Embedder"),
        ("src/retrieval/indexer.py", "Indexer"),
        ("scripts/index_corpus.py", "Script d'indexation"),
        ("scripts/test_embedder_simple.py", "Test simple"),
        ("tests/test_embedder.py", "Tests unitaires embedder"),
        ("tests/test_indexer.py", "Tests unitaires indexer"),
        ("TESTS_ETAPE_1.1.md", "Guide de tests"),
        ("README_ETAPE_1.1.md", "Guide complet"),
    ]
    
    for filepath, desc in files_to_check:
        if not check_file_exists(filepath, desc):
            all_ok = False
    
    # 2. Dépendances Python
    print("\n[2/4] Dépendances Python")
    deps_to_check = [
        ("torch", "PyTorch"),
        ("sentence_transformers", "Sentence Transformers"),
        ("qdrant_client", "Qdrant Client"),
    ]
    
    for module, desc in deps_to_check:
        if not check_import(module, desc):
            all_ok = False
            print(f"    → Installer avec: pip install {module}")
    
    # 3. Modules du projet
    print("\n[3/4] Modules du projet")
    project_modules = [
        ("src.retrieval.embedder", "Embedder"),
        ("src.retrieval.indexer", "Indexer"),
    ]
    
    # Ajouter le répertoire racine au path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    
    for module, desc in project_modules:
        if not check_import(module, desc):
            all_ok = False
    
    # 4. Données
    print("\n[4/4] Données")
    data_files = [
        ("data/processed/code_irpp_is_2026.jsonl", "Corpus JSONL"),
    ]
    
    for filepath, desc in data_files:
        if check_file_exists(filepath, desc):
            # Compter les lignes
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    lines = sum(1 for line in f if line.strip())
                print(f"    → {lines} passages")
            except:
                pass
        else:
            all_ok = False
    
    # 5. Qdrant (optionnel pour cette vérification)
    print("\n[5/5] Qdrant (optionnel - sera vérifié lors des tests)")
    try:
        from qdrant_client import QdrantClient
        client = QdrantClient(host="localhost", port=6333, timeout=2)
        client.get_collections()
        print("  ✓ Qdrant accessible sur localhost:6333")
    except Exception as e:
        print("  ⚠ Qdrant non accessible (normal si pas encore lancé)")
        print(f"    → Lancer avec: docker run -d -p 6333:6333 --name qdrant qdrant/qdrant")
    
    # Résumé
    print("\n" + "="*80)
    if all_ok:
        print("✓ ÉTAPE 1.1 PRÊTE À ÊTRE TESTÉE")
        print("="*80)
        print("\nProchaines étapes:")
        print("1. Lancer Qdrant (si pas encore fait):")
        print("   docker run -d -p 6333:6333 --name qdrant qdrant/qdrant")
        print("\n2. Tester l'embedder:")
        print("   python scripts/test_embedder_simple.py")
        print("\n3. Indexer le corpus:")
        print("   python scripts/index_corpus.py")
        print("\n4. (Optionnel) Lancer les tests unitaires:")
        print("   pytest tests/test_embedder.py tests/test_indexer.py -v")
        print("\nConsultez TESTS_ETAPE_1.1.md pour le guide détaillé.")
    else:
        print("✗ DES ÉLÉMENTS SONT MANQUANTS")
        print("="*80)
        print("\nVérifiez les erreurs ci-dessus et corrigez-les.")
    
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())

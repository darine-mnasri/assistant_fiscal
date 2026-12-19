"""Test simple de l'embedder sans pytest.

Usage: python scripts/test_embedder_simple.py
"""

import sys
from pathlib import Path

# Ajouter le répertoire racine au path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.retrieval.embedder import Embedder


def main():
    print("="*80)
    print("TEST SIMPLE DE L'EMBEDDER")
    print("="*80)
    
    # Test 1 : Chargement du modèle
    print("\n[Test 1/4] Chargement du modèle BGE-M3...")
    try:
        embedder = Embedder(model_name="BAAI/bge-m3")
        print(f"  ✓ {embedder}")
    except Exception as e:
        print(f"  ✗ ERREUR: {e}")
        return
    
    # Test 2 : Embedding d'un texte
    print("\n[Test 2/4] Génération d'embedding pour un texte...")
    try:
        text = "Qu'est-ce que la résidence habituelle en Tunisie ?"
        vec = embedder.embed_text(text)
        print(f"  ✓ Texte: {text}")
        print(f"  ✓ Dimension: {len(vec)}")
        print(f"  ✓ Premier élément: {vec[0]:.6f}")
        
        if len(vec) != 1024:
            print(f"  ✗ ERREUR: Dimension attendue 1024, obtenue {len(vec)}")
            return
    except Exception as e:
        print(f"  ✗ ERREUR: {e}")
        return
    
    # Test 3 : Batch d'embeddings
    print("\n[Test 3/4] Génération d'embeddings pour plusieurs textes...")
    try:
        texts = [
            "Quel est le taux d'IR sur les salaires ?",
            "Qu'est-ce qu'un chef de famille ?",
            "Article 2 du Code IRPP/IS"
        ]
        vecs = embedder.embed_batch(texts, show_progress=False)
        print(f"  ✓ Nombre de textes: {len(texts)}")
        print(f"  ✓ Nombre de vecteurs: {len(vecs)}")
        print(f"  ✓ Dimension: {len(vecs[0])}")
        
        if len(vecs) != len(texts):
            print(f"  ✗ ERREUR: Nombre de vecteurs incorrect")
            return
    except Exception as e:
        print(f"  ✗ ERREUR: {e}")
        return
    
    # Test 4 : Consistance
    print("\n[Test 4/4] Test de consistance...")
    try:
        text_test = "Test de consistance"
        vec1 = embedder.embed_text(text_test)
        vec2 = embedder.embed_text(text_test)
        
        diff = sum(abs(v1 - v2) for v1, v2 in zip(vec1, vec2))
        print(f"  ✓ Différence entre deux embeddings du même texte: {diff:.10f}")
        
        if diff > 1e-6:
            print(f"  ✗ ERREUR: Les embeddings ne sont pas consistants")
            return
        else:
            print(f"  ✓ Embeddings consistants")
    except Exception as e:
        print(f"  ✗ ERREUR: {e}")
        return
    
    # Résumé
    print("\n" + "="*80)
    print("TOUS LES TESTS SONT PASSÉS ✓")
    print("="*80)
    print("\nL'embedder est prêt à être utilisé !")
    print(f"Modèle: {embedder.model_name}")
    print(f"Device: {embedder.device}")
    print(f"Dimension: {embedder.dimension}")


if __name__ == "__main__":
    main()

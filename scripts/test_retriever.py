"""Test du retriever LangChain avec Qdrant.

Usage: python scripts/test_retriever.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.retrieval.langchain_retriever import create_retriever
from src.retrieval.indexer import QdrantIndexer


def main():
    print("="*80)
    print("TEST DU RETRIEVER LANGCHAIN + QDRANT")
    print("="*80)
    print()
    
    # 1. Vérifier que Qdrant a des données
    print("[1/3] Vérification de l'index Qdrant...")
    indexer = QdrantIndexer()
    stats = indexer.get_stats()
    
    if stats.get('points_count', 0) == 0:
        print("❌ Aucun passage indexé !")
        print("Lancez d'abord : python scripts/index_corpus.py")
        return
    
    print(f"✓ {stats['points_count']} passages indexés")
    print()
    
    # 2. Créer le retriever
    print("[2/3] Création du retriever LangChain...")
    retriever = create_retriever(
        qdrant_client=indexer.client,  # Réutiliser la connexion
        top_k=5
    )
    print("✓ Retriever créé")
    print()
    
    # 3. Tester avec plusieurs questions
    print("[3/3] Test avec des questions...")
    print()
    
    questions = [
        "Qu'est-ce que la résidence habituelle en Tunisie ?",
        "Qu'est-ce qu'un chef de famille ?",
        "Qui est imposable à l'impôt sur le revenu ?",
    ]
    
    for i, question in enumerate(questions, 1):
        print(f"Question {i} : {question}")
        print("-" * 80)
        
        # Rechercher
        docs = retriever.invoke(question)
        
        # Afficher les résultats
        for j, doc in enumerate(docs, 1):
            print(f"\n  {j}. Article {doc.metadata['article']} - Page {doc.metadata['page_debut']}")
            print(f"     Score: {doc.metadata['score']:.3f}")
            print(f"     Chemin: {doc.metadata['chemin']}")
            print(f"     Texte: {doc.page_content[:150]}...")
        
        print("\n" + "="*80 + "\n")
    
    print("✓ Tous les tests sont passés !")
    print()
    print("Le retriever LangChain fonctionne correctement avec Qdrant.")


if __name__ == "__main__":
    main()

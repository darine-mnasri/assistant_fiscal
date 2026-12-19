"""Script d'indexation du corpus dans Qdrant.

Usage:
    python scripts/index_corpus.py
    python scripts/index_corpus.py --clear  # Supprimer et recréer
    python scripts/index_corpus.py --file data/processed/autre.jsonl
"""

import argparse
import logging
import sys
from pathlib import Path

# Ajouter le répertoire racine au path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.retrieval import Embedder, QdrantIndexer


def main():
    parser = argparse.ArgumentParser(description="Indexer le corpus dans Qdrant")
    parser.add_argument(
        "--file",
        type=str,
        default="data/processed/code_irpp_is_2026.jsonl",
        help="Chemin vers le fichier JSONL à indexer"
    )
    parser.add_argument(
        "--collection",
        type=str,
        default="corpus_fiscal",
        help="Nom de la collection Qdrant"
    )
    parser.add_argument(
        "--clear",
        action="store_true",
        help="Supprimer la collection existante avant d'indexer"
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=32,
        help="Taille des batchs pour l'indexation"
    )
    parser.add_argument(
        "--qdrant-url",
        type=str,
        default="localhost",
        help="URL du serveur Qdrant"
    )
    parser.add_argument(
        "--qdrant-port",
        type=int,
        default=6333,
        help="Port du serveur Qdrant"
    )
    
    args = parser.parse_args()
    
    # Configuration du logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    logger = logging.getLogger(__name__)
    
    # Vérifier que le fichier existe
    if not Path(args.file).exists():
        logger.error(f"Fichier introuvable: {args.file}")
        sys.exit(1)
    
    logger.info("="*80)
    logger.info("INDEXATION DU CORPUS FISCAL DANS QDRANT")
    logger.info("="*80)
    logger.info(f"Fichier: {args.file}")
    logger.info(f"Collection: {args.collection}")
    logger.info(f"Qdrant: {args.qdrant_url}:{args.qdrant_port}")
    logger.info(f"Clear collection: {args.clear}")
    logger.info(f"Batch size: {args.batch_size}")
    logger.info("="*80)
    
    try:
        # Créer l'embedder
        logger.info("\n[1/3] Chargement du modèle d'embeddings...")
        embedder = Embedder(model_name="BAAI/bge-m3")
        logger.info(f"  → {embedder}")
        
        # Créer l'indexeur
        logger.info("\n[2/3] Connexion à Qdrant...")
        indexer = QdrantIndexer(
            collection_name=args.collection,
            embedder=embedder,
            qdrant_url=args.qdrant_url,
            qdrant_port=args.qdrant_port
        )
        logger.info(f"  → {indexer}")
        
        # Indexer
        logger.info("\n[3/3] Indexation du corpus...")
        stats = indexer.index_jsonl(
            args.file,
            batch_size=args.batch_size,
            clear_collection=args.clear
        )
        
        # Résumé
        logger.info("\n" + "="*80)
        logger.info("INDEXATION TERMINÉE")
        logger.info("="*80)
        logger.info(f"Passages indexés: {stats['indexed']}/{stats['total_passages']}")
        logger.info(f"Temps total: {stats['time_seconds']:.2f}s")
        logger.info(f"Vitesse: {stats['passages_per_second']:.1f} passages/s")
        
        # Stats finales
        final_stats = indexer.get_stats()
        logger.info(f"\nPoints dans Qdrant: {final_stats['points_count']}")
        logger.info(f"Statut: {final_stats['status']}")
        logger.info("="*80)
        
    except KeyboardInterrupt:
        logger.warning("\nInterruption par l'utilisateur")
        sys.exit(1)
    except Exception as e:
        logger.error(f"\nErreur: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

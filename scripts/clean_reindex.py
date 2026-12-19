"""Supprimer et ré-indexer proprement le corpus."""

import logging
import sys
import shutil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.retrieval import Embedder, QdrantIndexer

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def main():
    logger.info("=" * 80)
    logger.info("NETTOYAGE ET RÉ-INDEXATION COMPLÈTE")
    logger.info("=" * 80)
    
    # 1. Supprimer le dossier qdrant_data
    qdrant_path = Path("./qdrant_data")
    if qdrant_path.exists():
        logger.info(f"Suppression de {qdrant_path}...")
        shutil.rmtree(qdrant_path)
        logger.info("✓ Dossier supprimé")
    else:
        logger.info("Pas de dossier qdrant_data existant")
    
    # 2. Créer l'embedder
    logger.info("\nChargement du modèle BGE-M3...")
    embedder = Embedder()
    logger.info(f"✓ {embedder}")
    
    # 3. Créer l'indexeur (créera automatiquement la collection)
    logger.info("\nCréation de la nouvelle collection...")
    indexer = QdrantIndexer(embedder=embedder)
    logger.info("✓ Collection créée")
    
    # 4. Indexer
    logger.info("\nIndexation des 240 passages...")
    stats = indexer.index_jsonl(
        "data/processed/code_irpp_is_2026.jsonl",
        batch_size=32,
        clear_collection=False  # Pas besoin, collection vient d'être créée
    )
    
    # 5. Vérification finale
    logger.info("\n" + "=" * 80)
    logger.info("RÉSULTAT")
    logger.info("=" * 80)
    logger.info(f"Passages indexés: {stats['indexed']}/{stats['total_passages']}")
    logger.info(f"Temps: {stats['time_seconds']:.1f}s")
    logger.info(f"Vitesse: {stats['passages_per_second']:.1f} passages/s")
    
    final_stats = indexer.get_stats()
    logger.info(f"\nPoints dans Qdrant: {final_stats['points_count']}")
    
    if final_stats['points_count'] == 240:
        logger.info("✓ Indexation réussie - pas de doublons")
    else:
        logger.warning(f"⚠ Nombre de points inattendu (attendu: 240, trouvé: {final_stats['points_count']})")
    
    logger.info("=" * 80)

if __name__ == "__main__":
    main()

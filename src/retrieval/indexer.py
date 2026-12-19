"""Indexation des passages dans Qdrant.

Usage:
    indexer = QdrantIndexer(collection_name="corpus_fiscal")
    indexer.index_jsonl("data/processed/code_irpp_is_2026.jsonl")
    stats = indexer.get_stats()
"""

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Dict, List, Optional
from uuid import UUID

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

from .embedder import Embedder

logger = logging.getLogger(__name__)


def passage_id_to_uuid(passage_id: str) -> str:
    """Convertit un passage ID en UUID déterministe via MD5 hash.
    
    Args:
        passage_id: ID du passage (ex: "code_irpp_is/2026/art1/1")
        
    Returns:
        UUID string (ex: "7af2bd2c-1c05-32a1-8d25-5e3d762928fa")
        
    Note:
        La conversion est déterministe : le même passage_id génère
        toujours le même UUID. Ceci permet à Qdrant d'écraser
        automatiquement les doublons lors d'un upsert.
    """
    md5_hash = hashlib.md5(passage_id.encode('utf-8')).hexdigest()
    return str(UUID(md5_hash))


class QdrantIndexer:
    """Indexe les passages dans Qdrant avec leurs embeddings."""
    
    def __init__(
        self,
        collection_name: str = "corpus_fiscal",
        embedder: Optional[Embedder] = None,
        qdrant_url: str = "localhost",
        qdrant_port: int = 6333,
        distance: Distance = Distance.COSINE
    ):
        """Initialise l'indexeur Qdrant.
        
        Args:
            collection_name: Nom de la collection Qdrant
            embedder: Instance de Embedder (créée si None)
            qdrant_url: URL du serveur Qdrant
            qdrant_port: Port du serveur Qdrant
            distance: Métrique de distance (COSINE, EUCLID, DOT)
        """
        self.collection_name = collection_name
        self.distance = distance
        
        # Créer l'embedder si non fourni
        if embedder is None:
            logger.info("Création d'un nouvel Embedder...")
            self.embedder = Embedder()
        else:
            self.embedder = embedder
        
        # Connexion à Qdrant
        logger.info(f"Tentative de connexion à Qdrant ({qdrant_url}:{qdrant_port})...")
        try:
            self.client = QdrantClient(host=qdrant_url, port=qdrant_port, timeout=5)
            # Tester la connexion
            self.client.get_collections()
            logger.info("Connecté à Qdrant via Docker")
        except Exception as e:
            logger.warning(f"Impossible de se connecter à Qdrant sur {qdrant_url}:{qdrant_port}")
            # Mode local avec persistance sur disque
            local_path = "./qdrant_data"
            logger.info(f"Utilisation de Qdrant en mode local (sauvegardé dans {local_path})...")
            self.client = QdrantClient(path=local_path)
        
        # Créer la collection si elle n'existe pas
        self._ensure_collection_exists()
    
    def _ensure_collection_exists(self):
        """Crée la collection si elle n'existe pas."""
        collections = self.client.get_collections().collections
        collection_names = [c.name for c in collections]
        
        if self.collection_name in collection_names:
            logger.info(f"Collection '{self.collection_name}' existe déjà")
            # Vérifier la dimension
            info = self.client.get_collection(self.collection_name)
            existing_dim = info.config.params.vectors.size
            if existing_dim != self.embedder.dimension:
                raise ValueError(
                    f"Dimension mismatch: collection a {existing_dim}, "
                    f"embedder a {self.embedder.dimension}. "
                    f"Supprimez la collection ou changez le modèle."
                )
        else:
            logger.info(f"Création de la collection '{self.collection_name}'...")
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.embedder.dimension,
                    distance=self.distance
                )
            )
            logger.info(f"Collection créée avec dimension {self.embedder.dimension}")
    
    def index_jsonl(
        self,
        jsonl_path: str,
        batch_size: int = 32,
        clear_collection: bool = False,
        skip_existing: bool = True
    ) -> Dict[str, int]:
        """Indexe un fichier JSONL dans Qdrant.
        
        Args:
            jsonl_path: Chemin vers le fichier JSONL
            batch_size: Taille des batchs pour l'indexation
            clear_collection: Supprimer les points existants avant d'indexer
            skip_existing: Skip les passages déjà indexés (vérifie par hash)
            
        Returns:
            Statistiques d'indexation
        """
        jsonl_path = Path(jsonl_path)
        
        if not jsonl_path.exists():
            raise FileNotFoundError(f"Fichier introuvable: {jsonl_path}")
        
        logger.info(f"Chargement de {jsonl_path}...")
        
        # Supprimer les points existants si demandé
        if clear_collection:
            logger.warning(f"Suppression de tous les points de '{self.collection_name}'...")
            self.client.delete_collection(self.collection_name)
            self._ensure_collection_exists()
        
        # Charger les passages
        passages = []
        with open(jsonl_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    passages.append(json.loads(line))
        
        logger.info(f"{len(passages)} passages chargés")
        
        # Récupérer les hash déjà indexés si skip_existing
        existing_hashes = set()
        if skip_existing and not clear_collection:
            logger.info("Vérification des passages déjà indexés...")
            try:
                # Récupérer tous les points avec leur hash
                offset = None
                while True:
                    result, offset = self.client.scroll(
                        collection_name=self.collection_name,
                        limit=100,
                        offset=offset,
                        with_payload=["hash"]
                    )
                    for point in result:
                        if "hash" in point.payload:
                            existing_hashes.add(point.payload["hash"])
                    if offset is None:
                        break
                logger.info(f"  → {len(existing_hashes)} passages déjà indexés")
            except Exception as e:
                logger.warning(f"Impossible de vérifier les passages existants: {e}")
        
        # Filtrer les passages à indexer
        if skip_existing and existing_hashes:
            passages_to_index = [p for p in passages if p["hash"] not in existing_hashes]
            skipped = len(passages) - len(passages_to_index)
            if skipped > 0:
                logger.info(f"  → {skipped} passages déjà présents (skipped)")
                logger.info(f"  → {len(passages_to_index)} passages à indexer")
            passages = passages_to_index
        
        if len(passages) == 0:
            logger.info("Aucun nouveau passage à indexer")
            return {
                "total_passages": 0,
                "indexed": 0,
                "skipped": len(existing_hashes),
                "time_seconds": 0,
                "passages_per_second": 0
            }
        
        # Indexation par batch
        start_time = time.time()
        total_indexed = 0
        
        for i in range(0, len(passages), batch_size):
            batch = passages[i:i + batch_size]
            
            # Extraire les textes à indexer
            texts_to_embed = [p["texte_indexe"] for p in batch]
            
            # Générer les embeddings
            logger.info(f"Génération embeddings batch {i//batch_size + 1}/{(len(passages)-1)//batch_size + 1}...")
            embeddings = self.embedder.embed_batch(texts_to_embed, batch_size=batch_size)
            
            # Préparer les points Qdrant
            points = []
            for passage, embedding in zip(batch, embeddings):
                # Préparer le payload (métadonnées)
                payload = {
                    "id": passage["id"],
                    "document_id": passage["document_id"],
                    "edition": passage["edition"],
                    "chapitre": passage["chapitre"],
                    "section": passage["section"],
                    "sous_section": passage["sous_section"],
                    "rubrique": passage["rubrique"],
                    "article": passage["article"],
                    "passage": passage["passage"],
                    "nb_passages_article": passage["nb_passages_article"],
                    "page_debut": passage["page_debut"],
                    "pages": passage["pages"],
                    "statut": passage["statut"],
                    "modifie_par": passage["modifie_par"],
                    "renvois": passage["renvois"],
                    "notes_bas_de_page": passage["notes_bas_de_page"],
                    "chemin": passage["chemin"],
                    "texte": passage["texte"],
                    "hash": passage["hash"]
                }
                
                # Créer le point avec UUID déterministe depuis passage ID
                # Permet d'écraser automatiquement les doublons lors d'un upsert
                point = PointStruct(
                    id=passage_id_to_uuid(passage["id"]),  # UUID déterministe
                    vector=embedding,
                    payload=payload
                )
                points.append(point)
            
            # Uploader dans Qdrant
            self.client.upsert(
                collection_name=self.collection_name,
                points=points
            )
            
            total_indexed += len(points)
            logger.info(f"  → {total_indexed}/{len(passages)} passages indexés")
        
        elapsed = time.time() - start_time
        
        stats = {
            "total_passages": len(passages),
            "indexed": total_indexed,
            "time_seconds": elapsed,
            "passages_per_second": total_indexed / elapsed if elapsed > 0 else 0
        }
        
        logger.info(f"Indexation terminée en {elapsed:.2f}s ({stats['passages_per_second']:.1f} passages/s)")
        
        return stats
    
    def get_stats(self) -> Dict:
        """Retourne les statistiques de la collection."""
        try:
            info = self.client.get_collection(self.collection_name)
            return {
                "collection_name": self.collection_name,
                "points_count": info.points_count,
                "vectors_count": info.vectors_count,
                "indexed_vectors_count": info.indexed_vectors_count,
                "status": info.status.name
            }
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des stats: {e}")
            return {}
    
    def delete_collection(self):
        """Supprime la collection."""
        logger.warning(f"Suppression de la collection '{self.collection_name}'...")
        self.client.delete_collection(self.collection_name)
        logger.info("Collection supprimée")
    
    def __repr__(self) -> str:
        stats = self.get_stats()
        points = stats.get("points_count", 0)
        return f"QdrantIndexer(collection={self.collection_name}, points={points})"


if __name__ == "__main__":
    # Test simple
    logging.basicConfig(level=logging.INFO)
    
    # Créer un indexeur
    indexer = QdrantIndexer(collection_name="corpus_fiscal_test")
    
    # Afficher les stats
    print(f"\n{indexer}")
    print(f"\nStats: {indexer.get_stats()}")

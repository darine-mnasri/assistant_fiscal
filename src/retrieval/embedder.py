"""Wrapper pour le modèle d'embeddings BGE-M3.

Usage:
    embedder = Embedder(model_name="BAAI/bge-m3")
    vec = embedder.embed_text("Qu'est-ce que la résidence habituelle ?")
    print(f"Dimension: {len(vec)}")  # 1024
"""

import logging
from typing import List, Union

import torch
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)


class Embedder:
    """Génère des embeddings vectoriels avec BGE-M3."""
    
    def __init__(
        self,
        model_name: str = "BAAI/bge-m3",
        device: str = None,
        normalize: bool = True
    ):
        """Initialise le modèle d'embeddings.
        
        Args:
            model_name: Nom du modèle HuggingFace
            device: 'cuda', 'cpu' ou None (auto-détection)
            normalize: Normaliser les vecteurs (recommandé pour recherche)
        """
        self.model_name = model_name
        self.normalize = normalize
        
        # Auto-détection du device
        if device is None:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device
        
        logger.info(f"Chargement du modèle {model_name} sur {self.device}...")
        
        # Charger le modèle
        self.model = SentenceTransformer(model_name, device=self.device)
        
        # Dimension des embeddings
        self.dimension = self.model.get_sentence_embedding_dimension()
        
        logger.info(f"Modèle chargé. Dimension: {self.dimension}")
    
    def embed_text(self, text: str) -> List[float]:
        """Génère l'embedding d'un texte.
        
        Args:
            text: Texte à encoder
            
        Returns:
            Vecteur d'embeddings (liste de floats)
        """
        if not text or not text.strip():
            raise ValueError("Le texte ne peut pas être vide")
        
        # Générer l'embedding
        embedding = self.model.encode(
            text,
            normalize_embeddings=self.normalize,
            convert_to_numpy=True
        )
        
        return embedding.tolist()
    
    def embed_batch(
        self,
        texts: List[str],
        batch_size: int = 32,
        show_progress: bool = False
    ) -> List[List[float]]:
        """Génère les embeddings pour plusieurs textes (optimisé).
        
        Args:
            texts: Liste de textes à encoder
            batch_size: Taille des batchs pour le traitement
            show_progress: Afficher la barre de progression
            
        Returns:
            Liste de vecteurs d'embeddings
        """
        if not texts:
            return []
        
        # Filtrer les textes vides
        valid_texts = [t for t in texts if t and t.strip()]
        
        if len(valid_texts) != len(texts):
            logger.warning(f"{len(texts) - len(valid_texts)} textes vides ignorés")
        
        # Générer les embeddings par batch
        embeddings = self.model.encode(
            valid_texts,
            batch_size=batch_size,
            normalize_embeddings=self.normalize,
            convert_to_numpy=True,
            show_progress_bar=show_progress
        )
        
        return embeddings.tolist()
    
    def get_dimension(self) -> int:
        """Retourne la dimension des embeddings."""
        return self.dimension
    
    def __repr__(self) -> str:
        return f"Embedder(model={self.model_name}, device={self.device}, dim={self.dimension})"


if __name__ == "__main__":
    # Test simple
    logging.basicConfig(level=logging.INFO)
    
    embedder = Embedder()
    
    # Test 1 : Un seul texte
    text = "Qu'est-ce que la résidence habituelle en Tunisie ?"
    vec = embedder.embed_text(text)
    print(f"\nTest 1 - Embedding d'un texte:")
    print(f"  Texte: {text}")
    print(f"  Dimension: {len(vec)}")
    print(f"  Premier élément: {vec[0]:.6f}")
    
    # Test 2 : Plusieurs textes
    texts = [
        "Quel est le taux d'IR sur les salaires ?",
        "Qu'est-ce qu'un chef de famille ?",
        "Article 2 du Code IRPP/IS"
    ]
    vecs = embedder.embed_batch(texts, show_progress=True)
    print(f"\nTest 2 - Batch de {len(texts)} textes:")
    print(f"  Nombre de vecteurs: {len(vecs)}")
    print(f"  Dimension: {len(vecs[0])}")
    
    print(f"\n{embedder}")

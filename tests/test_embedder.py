"""Tests pour le module Embedder."""

import pytest
from src.retrieval.embedder import Embedder


@pytest.fixture
def embedder():
    """Fixture pour créer un embedder."""
    return Embedder(model_name="BAAI/bge-m3")


def test_embedder_initialization(embedder):
    """Test que l'embedder se charge correctement."""
    assert embedder is not None
    assert embedder.dimension == 1024  # BGE-M3 a une dimension de 1024
    assert embedder.device in ["cuda", "cpu"]


def test_embed_single_text(embedder):
    """Test l'embedding d'un seul texte."""
    text = "Qu'est-ce que la résidence habituelle en Tunisie ?"
    embedding = embedder.embed_text(text)
    
    assert isinstance(embedding, list)
    assert len(embedding) == 1024
    assert all(isinstance(x, float) for x in embedding)
    
    # Vérifier que le vecteur est normalisé (norme proche de 1)
    import math
    norm = math.sqrt(sum(x**2 for x in embedding))
    assert abs(norm - 1.0) < 0.01


def test_embed_empty_text(embedder):
    """Test qu'un texte vide lève une erreur."""
    with pytest.raises(ValueError):
        embedder.embed_text("")
    
    with pytest.raises(ValueError):
        embedder.embed_text("   ")


def test_embed_batch(embedder):
    """Test l'embedding de plusieurs textes."""
    texts = [
        "Quel est le taux d'IR sur les salaires ?",
        "Qu'est-ce qu'un chef de famille ?",
        "Article 2 du Code IRPP/IS"
    ]
    
    embeddings = embedder.embed_batch(texts)
    
    assert len(embeddings) == 3
    assert all(len(emb) == 1024 for emb in embeddings)


def test_embed_batch_with_empty_texts(embedder):
    """Test que les textes vides sont ignorés dans un batch."""
    texts = [
        "Texte valide",
        "",
        "Autre texte valide"
    ]
    
    embeddings = embedder.embed_batch(texts)
    
    # Les textes vides sont filtrés
    assert len(embeddings) == 2


def test_embed_consistency(embedder):
    """Test que le même texte produit le même embedding."""
    text = "Test de consistance"
    
    emb1 = embedder.embed_text(text)
    emb2 = embedder.embed_text(text)
    
    # Vérifier que les embeddings sont identiques
    assert len(emb1) == len(emb2)
    for v1, v2 in zip(emb1, emb2):
        assert abs(v1 - v2) < 1e-6


def test_different_texts_different_embeddings(embedder):
    """Test que des textes différents produisent des embeddings différents."""
    text1 = "La résidence habituelle"
    text2 = "Le taux d'impôt"
    
    emb1 = embedder.embed_text(text1)
    emb2 = embedder.embed_text(text2)
    
    # Calculer la différence
    diff = sum(abs(v1 - v2) for v1, v2 in zip(emb1, emb2))
    
    # Les embeddings doivent être différents
    assert diff > 0.1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

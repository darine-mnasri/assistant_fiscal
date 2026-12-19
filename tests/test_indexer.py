"""Tests pour le module QdrantIndexer."""

import json
import tempfile
from pathlib import Path

import pytest
from qdrant_client import QdrantClient

from src.retrieval.embedder import Embedder
from src.retrieval.indexer import QdrantIndexer


@pytest.fixture
def sample_jsonl():
    """Crée un fichier JSONL temporaire pour les tests."""
    # Créer quelques passages de test
    passages = [
        {
            "id": "test/2026/art1/1",
            "document_id": "test_code",
            "edition": "2026",
            "chapitre": "Chapitre I",
            "section": "Section I",
            "sous_section": "",
            "rubrique": "",
            "article": "1",
            "passage": 1,
            "nb_passages_article": 1,
            "page_debut": 1,
            "pages": [1],
            "statut": "en_vigueur",
            "modifie_par": [],
            "renvois": [],
            "notes_bas_de_page": [],
            "chemin": "Chapitre I > Section I > Article 1",
            "texte": "Ceci est le texte de l'article 1 pour les tests.",
            "texte_indexe": "Chapitre I > Section I > Article 1\nCeci est le texte de l'article 1 pour les tests.",
            "hash": "test_hash_1"
        },
        {
            "id": "test/2026/art2/1",
            "document_id": "test_code",
            "edition": "2026",
            "chapitre": "Chapitre I",
            "section": "Section I",
            "sous_section": "",
            "rubrique": "",
            "article": "2",
            "passage": 1,
            "nb_passages_article": 1,
            "page_debut": 2,
            "pages": [2],
            "statut": "en_vigueur",
            "modifie_par": [],
            "renvois": ["1"],
            "notes_bas_de_page": [],
            "chemin": "Chapitre I > Section I > Article 2",
            "texte": "Ceci est le texte de l'article 2, qui fait référence à l'article 1.",
            "texte_indexe": "Chapitre I > Section I > Article 2\nCeci est le texte de l'article 2, qui fait référence à l'article 1.",
            "hash": "test_hash_2"
        }
    ]
    
    # Écrire dans un fichier temporaire
    temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.jsonl', delete=False, encoding='utf-8')
    for passage in passages:
        temp_file.write(json.dumps(passage, ensure_ascii=False) + '\n')
    temp_file.close()
    
    yield temp_file.name
    
    # Nettoyage
    Path(temp_file.name).unlink()


@pytest.fixture
def test_collection_name():
    """Nom unique pour la collection de test."""
    return "test_corpus_fiscal"


@pytest.fixture
def indexer(test_collection_name):
    """Fixture pour créer un indexeur de test."""
    embedder = Embedder(model_name="BAAI/bge-m3")
    idx = QdrantIndexer(
        collection_name=test_collection_name,
        embedder=embedder
    )
    
    yield idx
    
    # Nettoyage : supprimer la collection de test
    try:
        idx.delete_collection()
    except:
        pass


def test_qdrant_connection():
    """Test de connexion à Qdrant."""
    try:
        client = QdrantClient(host="localhost", port=6333)
        collections = client.get_collections()
        assert collections is not None
    except Exception as e:
        pytest.skip(f"Qdrant non disponible: {e}")


def test_indexer_initialization(indexer):
    """Test que l'indexeur s'initialise correctement."""
    assert indexer is not None
    assert indexer.embedder is not None
    assert indexer.client is not None
    
    # Vérifier que la collection existe
    stats = indexer.get_stats()
    assert stats["collection_name"] == indexer.collection_name


def test_index_jsonl(indexer, sample_jsonl):
    """Test l'indexation d'un fichier JSONL."""
    stats = indexer.index_jsonl(sample_jsonl, batch_size=2)
    
    assert stats["total_passages"] == 2
    assert stats["indexed"] == 2
    assert stats["time_seconds"] > 0
    
    # Vérifier que les points sont bien dans Qdrant
    final_stats = indexer.get_stats()
    assert final_stats["points_count"] == 2


def test_index_nonexistent_file(indexer):
    """Test qu'un fichier inexistant lève une erreur."""
    with pytest.raises(FileNotFoundError):
        indexer.index_jsonl("fichier_inexistant.jsonl")


def test_collection_stats(indexer, sample_jsonl):
    """Test la récupération des statistiques."""
    # Avant indexation
    stats_before = indexer.get_stats()
    assert stats_before["points_count"] == 0
    
    # Indexer
    indexer.index_jsonl(sample_jsonl)
    
    # Après indexation
    stats_after = indexer.get_stats()
    assert stats_after["points_count"] == 2
    assert stats_after["status"] in ["green", "GREEN"]


def test_clear_and_reindex(indexer, sample_jsonl):
    """Test la suppression et réindexation."""
    # Première indexation
    indexer.index_jsonl(sample_jsonl)
    stats1 = indexer.get_stats()
    assert stats1["points_count"] == 2
    
    # Réindexer avec clear=True
    indexer.index_jsonl(sample_jsonl, clear_collection=True)
    stats2 = indexer.get_stats()
    assert stats2["points_count"] == 2  # Toujours 2


def test_metadata_preserved(indexer, sample_jsonl):
    """Test que les métadonnées sont préservées dans Qdrant."""
    indexer.index_jsonl(sample_jsonl)
    
    # Récupérer un point
    result = indexer.client.scroll(
        collection_name=indexer.collection_name,
        limit=1
    )
    
    assert len(result[0]) > 0
    point = result[0][0]
    
    # Vérifier les métadonnées
    assert "article" in point.payload
    assert "texte" in point.payload
    assert "document_id" in point.payload
    assert point.payload["document_id"] == "test_code"
    assert point.payload["edition"] == "2026"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

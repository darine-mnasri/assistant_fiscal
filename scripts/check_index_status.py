"""Vérifier le statut de l'indexation."""
from qdrant_client import QdrantClient
import sys

try:
    client = QdrantClient(path='./qdrant_data')
    info = client.get_collection('corpus_fiscal')
    print(f"Points indexés: {info.points_count}")
    sys.stdout.flush()
except Exception as e:
    print(f"Erreur: {e}")
    sys.stdout.flush()

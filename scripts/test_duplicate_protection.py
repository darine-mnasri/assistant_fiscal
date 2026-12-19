"""Test de la protection contre les doublons."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.retrieval.indexer import QdrantIndexer

print("=" * 80)
print("TEST DE PROTECTION CONTRE LES DOUBLONS")
print("=" * 80)

# 1. Vérifier l'état actuel
indexer = QdrantIndexer()
stats_before = indexer.get_stats()
print(f"\nAvant : {stats_before['points_count']} points")

# 2. Essayer d'indexer à nouveau (sans --clear)
print("\nIndexation avec skip_existing=True (par défaut)...")
result = indexer.index_jsonl("data/processed/code_irpp_is_2026.jsonl")

print(f"\nRésultat :")
print(f"  - Passages à indexer : {result['total_passages']}")
print(f"  - Nouveaux indexés : {result['indexed']}")
print(f"  - Skipped : {result.get('skipped', 0)}")

# 3. Vérifier l'état final
stats_after = indexer.get_stats()
print(f"\nAprès : {stats_after['points_count']} points")

# 4. Verdict
if stats_before['points_count'] == stats_after['points_count'] == 240:
    print("\n✓ SUCCÈS : Pas de doublons créés !")
else:
    print(f"\n✗ ÉCHEC : {stats_after['points_count']} points (attendu: 240)")

"""Vérifier les doublons dans Qdrant."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from qdrant_client import QdrantClient

client = QdrantClient(path='./qdrant_data')

# Récupérer tous les points
points, _ = client.scroll(
    collection_name='corpus_fiscal', 
    limit=600,
    with_payload=True
)

print(f"Total points indexés: {len(points)}\n")

# Grouper par article
from collections import defaultdict
articles = defaultdict(list)

for p in points:
    article = p.payload.get('article')
    passage_id = p.payload.get('id')
    texte_preview = p.payload.get('texte', '')[:100]
    articles[article].append({
        'point_id': p.id,
        'passage_id': passage_id,
        'texte': texte_preview
    })

# Afficher les articles avec doublons
print("Articles avec plusieurs passages indexés:\n")
for article, passages in sorted(articles.items(), key=lambda x: len(x[1]), reverse=True)[:15]:
    if len(passages) > 1:
        print(f"Article {article}: {len(passages)} passages")
        for psg in passages[:3]:  # Afficher les 3 premiers
            print(f"  - ID: {psg['passage_id'][:40]}")
            print(f"    Texte: {psg['texte']}...")
        if len(passages) > 3:
            print(f"  ... et {len(passages) - 3} autres")
        print()

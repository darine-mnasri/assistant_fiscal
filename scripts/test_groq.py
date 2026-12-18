import os
import yaml
from dotenv import load_dotenv
from groq import Groq

load_dotenv(override=True)
client = Groq(api_key=os.environ["GROQ_API_KEY"])

# 1) Modèles disponibles pour votre compte
print("Modèles disponibles :")
for m in client.models.list().data:
    print(" -", m.id)

# 2) Modèle choisi dans la config
with open("config/models.yaml", encoding="utf-8") as f:
    cfg = yaml.safe_load(f)
modele = cfg["generator"]["name"]
if modele == "A_CHOISIR":
    raise SystemExit("\nChoisissez un modèle de chat dans la liste, "
                     "mettez-le dans config/models.yaml, puis relancez.")

messages = [{"role": "user", "content": "Réponds par un seul mot : bonjour"}]

# 3) Appel simple
rep = client.chat.completions.create(
    model=modele, messages=messages, temperature=0, max_tokens=50
)
print("\nRéponse :", rep.choices[0].message.content)
print("Arrêt :", rep.choices[0].finish_reason)

# 4) Probabilités des mots (utile pour l'approche b)
try:
    client.chat.completions.create(
        model=modele, messages=messages, temperature=0, max_tokens=400,
        logprobs=True, top_logprobs=1,
    )
    print("logprobs : OUI, disponibles")
except Exception as e:
    print("logprobs : NON, indisponibles ->", str(e)[:200])
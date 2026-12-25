"""Interface Streamlit de l'assistant réglementaire en fiscalité tunisienne.

Lancer, depuis la racine du projet :
    streamlit run app.py
"""
import time

import streamlit as st

from src.app import affichage as aff

st.set_page_config(page_title="Assistant fiscal tunisien", page_icon="⚖️", layout="centered")


@st.cache_resource(show_spinner="Chargement des modèles (une seule fois, environ une minute)…")
def charger_assistant():
    from src.generation.generateur import creer_generateur
    return creer_generateur()


@st.cache_data(show_spinner=False)
def charger_corpus():
    return aff.charger_corpus()


def afficher_echange(echange):
    """Affiche la réponse de l'assistant avec ses sources."""
    res, statut = echange["resultat"], echange["statut"]
    if statut == "erreur_service":
        st.error(echange["message"])
        return
    if statut == "erreur":
        st.error(aff.MESSAGE_ERREUR)
        return
    if statut == "inconnu":
        st.info(aff.MESSAGE_INCONNU)
        st.caption(aff.CONSEIL_INCONNU)
    else:
        if statut == "partielle":
            st.warning(aff.MESSAGE_PARTIEL)
        st.markdown(aff.echapper(res["reponse"]))
        sources = aff.sources_uniques(res.get("sources", []))
        if sources:
            st.markdown("**Sources :** " + " · ".join(aff.libelle_source(s) for s in sources)
                        + "  \n*Code IRPP/IS, édition 2026 (pages imprimées).*")
        extraits = aff.extraits_cites(res, charger_corpus())
        if extraits:
            with st.expander("Voir le texte du Code utilisé"):
                for e in extraits:
                    st.markdown(f"**{e['titre']}**")
                    st.markdown(aff.echapper(e["texte"]))
                    for n in e["notes"]:
                        st.caption(aff.echapper(n))
    if echange.get("duree"):
        st.caption(f"Réponse en {echange['duree']:.0f} s")


# --- Barre latérale ---------------------------------------------------------
with st.sidebar:
    st.header("À propos")
    st.write(
        "Cet assistant répond aux questions sur le **Code de l'IRPP et de l'IS, édition 2026**, "
        "en citant l'article et la page. Quand le Code ne contient pas la réponse, il dit "
        "**« je ne sais pas »**."
    )
    st.write("**Non couvert :** TVA, droits d'enregistrement, droit de timbre, autres éditions.")
    st.divider()
    st.subheader("Exemples")
    for i, ex in enumerate(aff.EXEMPLES):
        if st.button(ex, key=f"ex{i}", use_container_width=True):
            st.session_state["question_en_attente"] = ex
    st.divider()
    if st.button("Effacer la conversation", use_container_width=True):
        st.session_state["historique"] = []
    st.caption(aff.AVERTISSEMENT)

# --- Conversation -----------------------------------------------------------
st.title("⚖️ Assistant fiscal tunisien")
st.caption("Code de l'IRPP et de l'IS · édition 2026")

historique = st.session_state.setdefault("historique", [])
for e in historique:
    with st.chat_message("user"):
        st.markdown(aff.echapper(e["question"]))
    with st.chat_message("assistant"):
        afficher_echange(e)

saisie = st.chat_input("Posez votre question sur le Code IRPP / IS…")
question = saisie or st.session_state.pop("question_en_attente", None)

if question:
    with st.chat_message("user"):
        st.markdown(aff.echapper(question))
    with st.chat_message("assistant"):
        debut = time.time()
        echange = {"question": question, "resultat": {}, "statut": "erreur_service", "message": ""}
        try:
            assistant = charger_assistant()
            with st.spinner("Recherche dans le Code et rédaction de la réponse (jusqu'à une minute)…"):
                res = assistant.repondre(question)
            echange.update(resultat=res, statut=aff.statut_reponse(res), duree=time.time() - debut)
        except Exception as erreur:  # quota Groq, clé absente, base vectorielle indisponible…
            echange["message"] = aff.message_quota(erreur)
        afficher_echange(echange)
    historique.append(echange)
    del historique[:-20]
import streamlit as st
import anthropic
import json
import os
import pandas as pd
import PyPDF2
import docx
from datetime import datetime
from dotenv import load_dotenv

# Charge les variables d'environnement
load_dotenv()

# Configuration de la page
st.set_page_config(
    page_title="Chatbot avec Mémoire",
    page_icon="🤖",
    layout="wide"
)

# Fonction pour convertir l'image en base64
def get_base64_image(image_path):
    """Convertit une image en base64 pour l'afficher dans le HTML"""
    import base64
    try:
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode()
    except Exception as e:
        print(f"Erreur lors du chargement du logo: {e}")
        return ""

# Charger le logo
logo_base64 = get_base64_image("reflex2.png")

# Style CSS pour logo dans le header
st.markdown(f"""
    <style>
    /* Logo dans le header principal */
    header[data-testid="stHeader"] {{
        background-color: transparent;
    }}
    
    .logo-header {{
        position: fixed;
        top: 1rem;
        left: 2rem;
        z-index: 999999;
    }}
    
    .logo-header img {{
        height: 80px;
        width: auto;
    }}
    </style>
    
    <div class="logo-header">
        <img src="data:image/png;base64,{logo_base64}" alt="Logo">
    </div>
""", unsafe_allow_html=True)

class ChatbotAvecMemoire:
    def __init__(self, api_key):
        self.client = anthropic.Anthropic(api_key=api_key)
        self.memoire_fichier = "memoire_chatbot.json"
        self.donnees = self.charger_memoire()
        
    def charger_memoire(self):
        if os.path.exists(self.memoire_fichier):
            try:
                with open(self.memoire_fichier, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if isinstance(data, dict) and "faits" in data:
                        return data
                    else:
                        return {"contexte": "", "faits": []}
            except json.JSONDecodeError:
                return {"contexte": "", "faits": []}
        return {"contexte": "", "faits": []}
    
    def sauvegarder_memoire(self):
        with open(self.memoire_fichier, 'w', encoding='utf-8') as f:
            json.dump(self.donnees, f, ensure_ascii=False, indent=2)
    
    def ajouter_donnees(self, nouvelles_donnees, source="Manuel"):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.donnees["faits"].append({
            "contenu": nouvelles_donnees,
            "date": timestamp,
            "source": source
        })
        self.sauvegarder_memoire()
        return True
    
    def importer_csv(self, fichier):
        """Importe des données depuis un fichier CSV"""
        try:
            df = pd.read_csv(fichier)
            
            # Convertir le DataFrame en texte structuré
            info = f"Données CSV importées ({len(df)} lignes):\n\n"
            info += f"Colonnes: {', '.join(df.columns)}\n\n"
            
            # Ajouter chaque ligne comme information
            for index, row in df.iterrows():
                ligne_info = " | ".join([f"{col}: {row[col]}" for col in df.columns])
                info += f"Ligne {index + 1}: {ligne_info}\n"
            
            self.ajouter_donnees(info, source=f"CSV: {fichier.name}")
            return True, len(df)
        except Exception as e:
            return False, str(e)
    
    def importer_pdf(self, fichier):
        """Importe du texte depuis un fichier PDF"""
        try:
            pdf_reader = PyPDF2.PdfReader(fichier)
            texte = ""
            
            for page_num, page in enumerate(pdf_reader.pages, 1):
                texte += f"\n--- Page {page_num} ---\n"
                texte += page.extract_text()
            
            self.ajouter_donnees(texte, source=f"PDF: {fichier.name}")
            return True, len(pdf_reader.pages)
        except Exception as e:
            return False, str(e)
    
    def importer_docx(self, fichier):
        """Importe du texte depuis un fichier Word"""
        try:
            doc = docx.Document(fichier)
            texte = ""
            
            for i, para in enumerate(doc.paragraphs, 1):
                if para.text.strip():
                    texte += para.text + "\n"
            
            self.ajouter_donnees(texte, source=f"DOCX: {fichier.name}")
            return True, len(doc.paragraphs)
        except Exception as e:
            return False, str(e)
    
    def importer_txt(self, fichier):
        """Importe du texte depuis un fichier TXT"""
        try:
            texte = fichier.read().decode('utf-8')
            self.ajouter_donnees(texte, source=f"TXT: {fichier.name}")
            return True, len(texte.split('\n'))
        except Exception as e:
            return False, str(e)
    
    def construire_contexte(self):
        if not self.donnees["faits"]:
            return "Aucune donnée n'a été fournie pour le moment."
        
        contexte = "Voici les informations que tu dois utiliser pour répondre aux questions:\n\n"
        for i, fait in enumerate(self.donnees["faits"], 1):
            source = fait.get('source', 'Inconnu')
            contexte += f"{i}. [Source: {source}]\n{fait['contenu']}\n\n"
        
        return contexte
    
    def poser_question(self, question, historique):
        contexte = self.construire_contexte()
        
        system_prompt = f"""Tu es un assistant utile qui répond aux questions en te basant UNIQUEMENT sur les données suivantes:

{contexte}

Instructions importantes:
- Réponds uniquement avec les informations fournies ci-dessus
- Si l'information n'est pas dans les données, dis-le clairement
- Sois précis et concis dans tes réponses
- Si tu cites des données CSV, présente-les de manière claire"""

        messages = []
        for msg in historique:
            messages.append({
                "role": msg["role"],
                "content": msg["content"]
            })
        
        messages.append({
            "role": "user",
            "content": question
        })
        
        try:
            response = self.client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=2000,
                system=system_prompt,
                messages=messages
            )
            
            return response.content[0].text
            
        except Exception as e:
            return f"❌ Erreur: {str(e)}"
    
    def reinitialiser_memoire(self):
        self.donnees = {"contexte": "", "faits": []}
        self.sauvegarder_memoire()
    
    def obtenir_donnees(self):
        return self.donnees["faits"]


# Initialisation de la session
if "messages" not in st.session_state:
    st.session_state.messages = []

if "chatbot" not in st.session_state:
    # Essayer de charger la clé API depuis Streamlit secrets d'abord, puis depuis .env
    try:
        api_key = st.secrets["ANTHROPIC_API_KEY"]
    except:
        api_key = os.getenv("ANTHROPIC_API_KEY")
    
    if api_key:
        st.session_state.chatbot = ChatbotAvecMemoire(api_key)
    else:
        st.error("❌ Clé API non trouvée dans le fichier .env ou Streamlit secrets")
        st.stop()

# Interface principale
st.title("🤖 REFLEX")

# Sidebar pour la gestion des données
with st.sidebar:
    st.header("📚 Base de Connaissances")
    
    # Onglets pour différentes méthodes d'import
    tab1, tab2 = st.tabs(["✍️ Saisie manuelle", "📁 Import fichiers"])
    
    with tab1:
        # Ajouter des données manuellement
        nouvelle_info = st.text_area(
            "Nouvelle information:",
            height=100,
            placeholder="Ex: Notre entreprise s'appelle TechSenegal..."
        )
        
        if st.button("💾 Enregistrer", use_container_width=True):
            if nouvelle_info.strip():
                st.session_state.chatbot.ajouter_donnees(nouvelle_info)
                st.success("✅ Information ajoutée !")
                st.rerun()
            else:
                st.warning("⚠️ Veuillez entrer une information")
    
    with tab2:
        # Upload de fichiers
        st.markdown("**Formats acceptés:**")
        st.markdown("- 📊 CSV")
        st.markdown("- 📄 PDF")
        st.markdown("- 📝 DOCX (Word)")
        st.markdown("- 📃 TXT")
        
        uploaded_file = st.file_uploader(
            "Choisir un fichier",
            type=['csv', 'pdf', 'docx', 'txt'],
            help="Sélectionnez un fichier à importer"
        )
        
        if uploaded_file is not None:
            file_extension = uploaded_file.name.split('.')[-1].lower()
            
            if st.button("📥 Importer", use_container_width=True):
                with st.spinner(f"Import de {uploaded_file.name}..."):
                    if file_extension == 'csv':
                        success, info = st.session_state.chatbot.importer_csv(uploaded_file)
                        if success:
                            st.success(f"✅ CSV importé ! {info} lignes ajoutées")
                        else:
                            st.error(f"❌ Erreur: {info}")
                    
                    elif file_extension == 'pdf':
                        success, info = st.session_state.chatbot.importer_pdf(uploaded_file)
                        if success:
                            st.success(f"✅ PDF importé ! {info} pages extraites")
                        else:
                            st.error(f"❌ Erreur: {info}")
                    
                    elif file_extension == 'docx':
                        success, info = st.session_state.chatbot.importer_docx(uploaded_file)
                        if success:
                            st.success(f"✅ Word importé ! {info} paragraphes extraits")
                        else:
                            st.error(f"❌ Erreur: {info}")
                    
                    elif file_extension == 'txt':
                        success, info = st.session_state.chatbot.importer_txt(uploaded_file)
                        if success:
                            st.success(f"✅ TXT importé ! {info} lignes extraites")
                        else:
                            st.error(f"❌ Erreur: {info}")
                    
                    st.rerun()
    
    st.divider()
    
    # Afficher les données en mémoire
    st.subheader("📋 Données enregistrées")
    donnees = st.session_state.chatbot.obtenir_donnees()
    
    if donnees:
        st.metric("Nombre d'informations", len(donnees))
        
        with st.expander("Voir toutes les données", expanded=False):
            for i, fait in enumerate(donnees, 1):
                source = fait.get('source', 'Inconnu')
                st.markdown(f"**{i}.** [{source}]")
                # Limiter l'affichage pour ne pas surcharger
                contenu_court = fait['contenu'][:200] + "..." if len(fait['contenu']) > 200 else fait['contenu']
                st.text(contenu_court)
                st.caption(f"📅 {fait['date']}")
                st.divider()
    else:
        st.info("Aucune donnée enregistrée")
    
    # Bouton de réinitialisation
    st.divider()
    if st.button("🗑️ Réinitialiser la mémoire", use_container_width=True):
        if st.checkbox("Confirmer la suppression"):
            st.session_state.chatbot.reinitialiser_memoire()
            st.session_state.messages = []
            st.success("✅ Mémoire réinitialisée !")
            st.rerun()

# Zone de conversation
st.header("💬 Conversation")

# Afficher l'historique des messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Input utilisateur
if prompt := st.chat_input("Posez votre question..."):
    # Ajouter le message utilisateur
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # Obtenir la réponse du chatbot
    with st.chat_message("assistant"):
        with st.spinner("Réflexion..."):
            response = st.session_state.chatbot.poser_question(
                prompt, 
                st.session_state.messages[:-1]
            )
        st.markdown(response)
    
    # Ajouter la réponse à l'historique
    st.session_state.messages.append({"role": "assistant", "content": response})

# Footer
st.divider()
col1, col2, col3 = st.columns(3)
with col1:
    if st.button("🔄 Nouvelle conversation", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

with col2:
    st.metric("Messages", len(st.session_state.messages))

with col3:
    st.metric("Données", len(st.session_state.chatbot.obtenir_donnees()))
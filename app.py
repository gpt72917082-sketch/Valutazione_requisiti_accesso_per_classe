import streamlit as st
import pandas as pd
import json

# =====================================================================
# 1. DEFINIZIONE DELLE REGOLE DELLE CLASSI DI CONCORSO (DATABASE JSON)
# =====================================================================
# Questo database simula lo schema relazionale del Blueprint.
# È guidato dai dati (data-driven) ed è facilmente estendibile.
RULES_DATABASE = {
    "A-01": {
        "class_name": "Arte e immagine nella scuola secondaria di I grado",
        "degrees": ["LM-4", "LM-89", "LS-4", "LS-95"],
        "total_cfu_required": 48,
        "valid_ssds": [
            "L-ART/01", "L-ART/02", "L-ART/03", "L-ART/04", 
            "ICAR/17", "ICAR/18", "ICAR/19", "M-FIL/04"
        ],
        "sub_conditions": [
            {
                "name": "Sotto-soglia 1: Estetica o Arte Contemporanea",
                "min_cfu": 12,
                "valid_ssds": ["L-ART/03", "M-FIL/04"]
            },
            {
                "name": "Sotto-soglia 2: Museologia e Restauro",
                "min_cfu": 12,
                "valid_ssds": ["L-ART/04"]
            },
            {
                "name": "Sotto-soglia 3: Storia dell'Arte Medievale e Moderna",
                "min_cfu": 12,
                "valid_ssds": ["L-ART/01", "L-ART/02"]
            },
            {
                "name": "Sotto-soglia 4: Discipline Grafiche e Storico-Artistiche",
                "min_cfu": 12,
                "valid_ssds": ["L-ART/01", "L-ART/02", "L-ART/04"]
            }
        ]
    },
    "A-20": {
        "class_name": "Fisica",
        "degrees": ["LM-40", "LM-44", "LM-4", "LS-45"],
        "total_cfu_required": 30,
        "valid_ssds": ["FIS/01", "FIS/02", "FIS/03", "FIS/04", "FIS/05", "FIS/06", "FIS/07", "FIS/08"],
        "sub_conditions": [
            {
                "name": "Fisica Sperimentale (FIS/01)",
                "min_cfu": 6,
                "valid_ssds": ["FIS/01"]
            }
        ]
    }
}

# Pre-popolamento per test rapidi
PRESET_CONFORME = [
    {"name": "Estetica", "ssd": "M-FIL/04", "cfu": 12},
    {"name": "Museologia", "ssd": "L-ART/04", "cfu": 12},
    {"name": "Storia dell'Arte Medievale", "ssd": "L-ART/01", "cfu": 12},
    {"name": "Storia dell'Arte Moderna", "ssd": "L-ART/02", "cfu": 12},
    {"name": "Disegno dell'Architettura", "ssd": "ICAR/17", "cfu": 12}
]

PRESET_NON_CONFORME = [
    {"name": "Storia dell'Arte Medievale", "ssd": "L-ART/01", "cfu": 12},
    {"name": "Storia dell'Arte Moderna", "ssd": "L-ART/02", "cfu": 12},
    {"name": "Museologia", "ssd": "L-ART/04", "cfu": 12},
    {"name": "Disegno Edile", "ssd": "ICAR/17", "cfu": 12}
    # Mancano i CFU in L-ART/03 o M-FIL/04 (Sotto-soglia 1)
]

# =====================================================================
# 2. MOTORE DI CALCOLO E BACKTRACKING PER IL MATCHING REQUISITI
# =====================================================================
def check_requirements(career_exams, rule_definition):
    total_required = rule_definition["total_cfu_required"]
    valid_ssds = set(rule_definition["valid_ssds"])
    sub_conditions = rule_definition["sub_conditions"]
    
    # Filtra esami idonei
    useful_exams = []
    total_available_cfu = 0
    for exam in career_exams:
        if exam["ssd"] in valid_ssds:
            useful_exams.append({
                "name": exam["name"],
                "ssd": exam["ssd"],
                "cfu": exam["cfu"],
                "remaining": exam["cfu"]
            })
            total_available_cfu += exam["cfu"]
            
    if total_available_cfu < total_required:
        return {
            "eligible": False,
            "reason": f"Totale CFU validi ({total_available_cfu}) inferiore al minimo richiesto di {total_required} CFU per questa classe di concorso.",
            "total_valid_cfu": total_available_cfu,
            "missing_cfu_total": total_required - total_available_cfu,
            "details": []
        }
        
    # Backtracking per allocare CFU evitando il "double-counting"
    conditions = [dict(cond) for cond in sub_conditions]
    conditions.sort(key=lambda x: len(x["valid_ssds"]))  # priorità a vincoli più restrittivi
    
    allocation_details = []
    
    def allocate_cfu(cond_index, current_exams):
        if cond_index == len(conditions):
            return True
            
        cond = conditions[cond_index]
        target_cfu = cond["min_cfu"]
        allowed_ssds = set(cond["valid_ssds"])
        matching_exams = [e for e in current_exams if e["ssd"] in allowed_ssds and e["remaining"] > 0]
        
        def dfs_sub(exam_idx, cfu_needed):
            if cfu_needed <= 0:
                return True
            if exam_idx >= len(matching_exams):
                return False
                
            exam = matching_exams[exam_idx]
            max_take = min(exam["remaining"], cfu_needed)
            
            for take in range(int(max_take), -1, -1):
                if take > 0:
                    exam["remaining"] -= take
                    if dfs_sub(exam_idx + 1, cfu_needed - take):
                        allocation_details.append({
                            "condition": cond["name"],
                            "exam_name": exam["name"],
                            "ssd": exam["ssd"],
                            "allocated_cfu": take
                        })
                        return True
                    exam["remaining"] += take  # Backtrack
                else:
                    if dfs_sub(exam_idx + 1, cfu_needed):
                        return True
            return False

        return dfs_sub(0, target_cfu) and allocate_cfu(cond_index + 1, current_exams)

    exams_working_copy = [dict(e) for e in useful_exams]
    if not allocate_cfu(0, exams_working_copy):
        return {
            "eligible": False,
            "reason": "La carriera possiede abbastanza CFU totali, ma non è possibile soddisfare contemporaneamente tutte le sotto-soglie senza duplicare (double-counting) l'utilizzo dei medesimi esami.",
            "total_valid_cfu": total_available_cfu,
            "missing_cfu_total": 0,
            "details": []
        }
        
    return {
        "eligible": True,
        "reason": f"Requisiti soddisfatti con successo! Trovati {total_available_cfu} CFU idonei totali sui {total_required} richiesti.",
        "total_valid_cfu": total_available_cfu,
        "missing_cfu_total": 0,
        "details": allocation_details
    }

# =====================================================================
# 3. INTERFACCIA STREAMLIT UX/UI
# =====================================================================
st.set_page_config(
    page_title="Valutazione Requisiti Docenti",
    page_icon="🎓",
    layout="wide"
)

# Custom CSS per rifinitura professionale
st.markdown("""
<style>
    .reportview-container { background: #f0f2f6; }
    .main-header { font-size: 2.2rem; font-weight: 700; color: #1E3A8A; margin-bottom: 0.5rem; }
    .subheader { font-size: 1.1rem; color: #4B5563; margin-bottom: 2rem; }
    .card-success { padding: 1.5rem; background-color: #ECFDF5; border-left: 6px solid #10B981; border-radius: 4px; margin-bottom: 1rem; }
    .card-error { padding: 1.5rem; background-color: #FEF2F2; border-left: 6px solid #EF4444; border-radius: 4px; margin-bottom: 1rem; }
    .card-info { padding: 1.5rem; background-color: #EFF6FF; border-left: 6px solid #3B82F6; border-radius: 4px; margin-bottom: 1rem; }
</style>
""", unsafe_style_width=True)

st.markdown('<div class="main-header">🎓 Valutatore Requisiti Accesso Insegnamento</div>', unsafe_allow_html=True)
st.markdown('<div class="subheader">Verifica istantanea del possesso dei requisiti curriculari ai sensi del D.P.R. 19/2016, D.M. 255/2023 e DPCM 23 agosto 2023</div>', unsafe_allow_html=True)

# Session State per gli esami
if "exams" not in st.session_state:
    st.session_state["exams"] = []

# Sidebar di configurazione
with st.sidebar:
    st.header("⚙️ Configurazione")
    
    # 1. Selezione Titolo di Studio
    degree_type = st.selectbox(
        "Tipo di Laurea Magistrale/Specialistica",
        options=["LM-4 (Architettura)", "LM-89 (Storia dell'Arte)", "LM-40 (Matematica)", "Altro Titolo"],
        index=0
    )
    degree_code = degree_type.split(" ")[0]
    
    # 2. Selezione Classe di Concorso Target
    target_class = st.selectbox(
        "Seleziona Classe di Concorso Target",
        options=list(RULES_DATABASE.keys()),
        format_func=lambda x: f"{x} - {RULES_DATABASE[x]['class_name']}"
    )
    
    rule = RULES_DATABASE[target_class]
    
    st.markdown("---")
    
    # 3. Opzione ex Art. 13 DPCM 23 Agosto 2023 (Seconda Abilitazione)
    st.subheader("💡 Seconda Abilitazione?")
    art_13_enabled = st.checkbox(
        "Applica Art. 13 (Percorsi 30 CFU)",
        help="Riservato a chi è già in possesso di abilitazione su altra classe di concorso o specializzazione sul sostegno. Riduce i controlli curriculari tradizionali e attiva la verifica dell'idoneità per il percorso abbreviato da 30 CFU."
    )
    
    if art_13_enabled:
        st.info("ℹ️ Ai sensi dell'Art. 13, l'accesso è diretto senza necessità di colmare i CFU mancanti delle tabelle ministeriali standard, a patto che il titolo di studio sia idoneo all'accesso alla classe di concorso.")

# Layout principale a colonne
col1, col2 = st.columns([3, 2])

with col1:
    st.subheader("📝 Inserimento Esami e Carriera")
    
    # Caricamento rapido presets
    col_pre1, col_pre2, col_pre3 = st.columns(3)
    with col_pre1:
        if st.button("📂 Esempio Conforme (A-01)"):
            st.session_state["exams"] = list(PRESET_CONFORME)
            st.rerun()
    with col_pre2:
        if st.button("📂 Esempio Non Conforme (A-01)"):
            st.session_state["exams"] = list(PRESET_NON_CONFORME)
            st.rerun()
    with col_pre3:
        if st.button("🗑️ Svuota Carriera"):
            st.session_state["exams"] = []
            st.rerun()
            
    st.markdown("---")
    
    # Form manuale di aggiunta esame
    with st.form("add_exam_form", clear_on_submit=True):
        f_col1, f_col2, f_col3 = st.columns([2, 1, 1])
        with f_col1:
            exam_name = st.text_input("Denominazione Insegnamento", placeholder="Es. Estetica")
        with f_col2:
            ssd = st.text_input("Codice SSD", placeholder="Es. M-FIL/04").upper().strip()
        with f_col3:
            cfu = st.number_input("CFU", min_value=1, max_value=30, value=6, step=1)
            
        submit_button = st.form_submit_button("➕ Aggiungi Esame alla Carriera")
        if submit_button and exam_name and ssd:
            st.session_state["exams"].append({"name": exam_name, "ssd": ssd, "cfu": cfu})
            st.toast(f"Esame '{exam_name}' aggiunto con successo!")
            st.rerun()

    # Tabella riepilogativa esami inseriti
    if len(st.session_state["exams"]) > 0:
        df_exams = pd.DataFrame(st.session_state["exams"])
        st.markdown("### Elenco Esami Inseriti")
        st.dataframe(df_exams, use_container_width=True)
        
        # Elimina ultimo elemento
        if st.button("🗑️ Rimuovi Ultimo Esame"):
            st.session_state["exams"].pop()
            st.rerun()
    else:
        st.warning("⚠️ Nessun esame inserito. Utilizza il modulo sopra o carica un esempio rapido.")

with col2:
    st.subheader("🔍 Esito della Valutazione")
    
    # Controllo di coerenza del Titolo di Studio prima dei CFU
    degree_eligible = degree_code in rule["degrees"]
    
    if len(st.session_state["exams"]) == 0:
        st.info("Inserisci gli esami a sinistra per visualizzare il report di idoneità.")
    else:
        # Se è abilitato l'Art. 13
        if art_13_enabled:
            if degree_eligible:
                st.markdown(
                    f"""
                    <div class="card-success">
                        <h3>🟢 IDONEO AL PERCORSO EX ART. 13</h3>
                        <p><b>Titolo di studio idoneo:</b> Il possesso della laurea {degree_code} ti consente l'accesso diretto ai percorsi abilitanti abbreviati da <b>30 CFU</b> per la classe di concorso <b>{target_class}</b>.</p>
                        <p>Non è richiesto il possesso dei CFU integrativi previsti dalle tabelle ordinarie A.</p>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
            else:
                st.markdown(
                    f"""
                    <div class="card-error">
                        <h3>🔴 NON IDONEO (Titolo non ammesso)</h3>
                        <p>La laurea <b>{degree_code}</b> non è un titolo di accesso valido per la classe di concorso <b>{target_class}</b>.</p>
                        <p>Anche per i percorsi ex Art. 13, è necessario essere in possesso di una laurea coerente.</p>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
        else:
            # Controllo Ordinario
            result = check_requirements(st.session_state["exams"], rule)
            
            # Caso 1: Laurea non idonea a monte
            if not degree_eligible:
                st.markdown(
                    f"""
                    <div class="card-error">
                        <h3>🔴 NON IDONEO (Laurea non coerente)</h3>
                        <p>La laurea <b>{degree_code}</b> non è tra i titoli previsti dal D.P.R. 19/2016 per l'accesso alla classe {target_class}. Le lauree idonee sono: {', '.join(rule['degrees'])}.</p>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
            
            # Caso 2: Laurea idonea, controlliamo i CFU
            elif result["eligible"]:
                st.markdown(
                    f"""
                    <div class="card-success">
                        <h3>🟢 IDONEO ALL'ACCESSO</h3>
                        <p><b>Laurea:</b> {degree_code} (Idonea)</p>
                        <p><b>CFU totali validi riscontrati:</b> {result['total_valid_cfu']} su {rule['total_cfu_required']} richiesti.</p>
                        <p>{result['reason']}</p>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
                
                # Visualizzazione dell'allocazione ottima
                st.markdown("#### Allocazione Ottimale dei CFU alle Sotto-soglie:")
                df_alloc = pd.DataFrame(result["details"])
                st.table(df_alloc)
                
            else:
                st.markdown(
                    f"""
                    <div class="card-error">
                        <h3>🔴 REQUISITI NON SODDISFATTI</h3>
                        <p><b>Laurea:</b> {degree_code} (Idonea)</p>
                        <p><b>CFU totali validi riscontrati:</b> {result['total_valid_cfu']} su {rule['total_cfu_required']} richiesti.</p>
                        <p><b>Dettaglio errore:</b> {result['reason']}</p>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
                
                if result["missing_cfu_total"] > 0:
                    st.metric(label="CFU Totali Mancanti", value=f"{result['missing_cfu_total']} CFU")
                
                st.markdown("#### Requisiti Curriculari Richiesti per " + target_class)
                for cond in rule["sub_conditions"]:
                    st.write(f"* **{cond['name']}**: Minimo **{cond['min_cfu']} CFU** nei settori: `{', '.join(cond['valid_ssds'])}`")

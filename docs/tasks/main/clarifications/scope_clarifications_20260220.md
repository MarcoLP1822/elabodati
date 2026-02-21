# Scope Clarifications — Agente Pianificazione Fiscale Autonomo

**Concept**: Agente AI che estrae dati dai documenti caricati e compila automaticamente il template Excel di pianificazione fiscale, proponendo scenari di ottimizzazione.

**Confirmed Boundaries**: Fix classificatore, riscrittura template_filler per Beta, estrazione completa multi-azienda, orchestrazione autonoma, validazione, 3 interfacce (CLI/Streamlit/MCP).

---

## Domanda 1: Output multi-azienda

I documenti coprono 4 società (Ciardiello Holding Srl, CG Rappresentanze SAS, Ciardiello Building SAS, AFG Farma Srl) + la persona fisica Gianluca Ciardiello. L'output deve essere:

- **A)** Un Excel separato per ogni entità (4 aziende + 1 PF = 5 file)
- **B)** Un unico Excel con tutti i dati consolidati
- **C)** Un Excel per azienda + uno consolidato di gruppo

<response></response>

## Domanda 2: Criteri di ottimizzazione fiscale

Per gli scenari di ottimizzazione nel foglio PF3, quali leve deve esplorare l'agente?

- Compensi amministratore (quanto prelevare come compenso vs dividendi)
- TFM (accantonamento trattamento fine mandato)
- Mix costi deducibili
- Distribuzione utili vs reinvestimento
- Altro (specificare)

<response></response>

## Domanda 3: Dati persona fisica (RPF)

I file RPF contengono i redditi personali di Gianluca Ciardiello (redditi da partecipazione, lavoro autonomo, ecc.). Questi dati vanno usati per:

- **A)** Solo il foglio Simulatore IRPEF personale
- **B)** Anche come input per gli scenari di ottimizzazione (es. quanto conviene spostare da reddito società a reddito personale)
- **C)** Entrambi

<response></response>

## Domanda 4: Anni di riferimento

I documenti coprono 2020-2024. Il template Beta ha 4 colonne anno nel foglio PF1. Quali anni caricare?

- **A)** Gli ultimi 4 disponibili (2021-2024)
- **B)** Tutti quelli disponibili, adattando il template se necessario
- **C)** L'utente sceglie quali anni

<response></response>

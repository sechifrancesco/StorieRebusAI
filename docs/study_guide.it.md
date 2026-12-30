> 🌐 **Lingua / Language:** [English](study_guide.en.md) · **Italiano** · [← Torna al README](README.it.md)

# Piano Didattico: I Tre Agenti Gemini (Gianni, Wilson e Pablo)

![I tre agenti Gianni, Wilson e Pablo al lavoro](agenti_storybook.jpg)

---

## 1. Obiettivo del progetto

Costruire, in **Python** e con l'SDK ufficiale di **Google Gemini** (`google-genai`), un piccolo **sistema multi-agente educativo** in cui tre agenti collaborano passandosi il testimone, mentre raccontano a video ogni operazione che compiono come se fosse una storia dal vivo.

Gli ingredienti principali del progetto sono:

1. **Voce narrante a video ("Diario di Bordo")**:
   Ogni agente ha un nome proprio e stampa nel terminale messaggi espressivi mentre lavora — ad esempio:
   > *"L'agente Gianni sta osservando con grande curiosità la fotografia..."*
   > *"L'agente Pablo sta cercando con lente d'ingrandimento tutti i nomi comuni di oggetti..."*

   A scopo didattico questo permette di vedere **in tempo reale** quando un agente inizia, cosa sta elaborando e quando passa il risultato al collega successivo.

2. **I tre protagonisti e i loro ruoli**:

| Agente | Ruolo | Input | Output | Abilità Gemini usata |
| :--- | :--- | :--- | :--- | :--- |
| **Gianni** | Lo Scrittore | Una foto scelta dall'utente | Storia breve (max **200 parole**) in italiano, stile **Gianni Rodari** | **Multimodalità** (visione di immagini + scrittura creativa) |
| **Wilson** | Il Traduttore | La storia di Gianni | Traduzione fedele e giocosa in **inglese** | **Traduzione stilistica** (mantenere ritmo e tono fiabesco) |
| **Pablo** | L'Illustratore | Il testo narrativo (IT e/o EN) | Libricino **stampabile (PDF + HTML)** con i nomi comuni di oggetti trasformati in piccole immagini inline | **Output strutturato (JSON)** + generazione/recupero icone + impaginazione |

---

## 2. Come interagiscono gli agenti (Architettura)

In un sistema multi-agente conviene separare gli **agenti specializzati** (ognuno bravo a fare una sola cosa) da un **Orchestratore** (`main.py`), il "regista" che passa l'output di un agente come input del successivo.

### Diagramma del flusso dei dati

```mermaid
flowchart LR
    U["Utente (Foto in ingresso)"] --> O["Orchestratore (main.py)"]
    O -->|"1. Passa la foto"| G["Agente Gianni (Storia stile Rodari, max 200 parole)"]
    G -->|"2. Testo in italiano"| W["Agente Wilson (Traduzione in inglese)"]
    G -->|"3a. Testo IT"| P["Agente Pablo (Nomi comuni -> Piccole immagini)"]
    W -->|"3b. Testo EN"| P
    P -->|"4. Impaginazione"| OUT["Libro bilingue stampabile (PDF + HTML)"]
```

### Come si "parlano" passo dopo passo (Diagramma di Sequenza)

```mermaid
sequenceDiagram
    participant U as Utente
    participant O as Orchestratore
    participant G as Agente Gianni
    participant W as Agente Wilson
    participant P as Agente Pablo

    U->>O: Fornisce "foto.jpg"
    O->>G: Inventa una favola (max 200 parole)
    Note over G: Stampa a video: "L'agente Gianni sta osservando con curiosità la foto..."
    G-->>O: Restituisce la storia in italiano

    O->>W: Traduci questa storia in inglese
    Note over W: Stampa a video: "L'agente Wilson sta eseguendo con coraggio la traduzione..."
    W-->>O: Restituisce la storia in inglese

    O->>P: Trasforma i nomi comuni di oggetti in immagini
    Note over P: Stampa a video: "L'agente Pablo sta scovando gli oggetti e impaginando il libro..."
    P-->>O: Genera e salva i file HTML e PDF stampabili
    O-->>U: Consegna il libro finale pronto da stampare!
```

---

## 3. Scelta del formato di output per Pablo

Per un libro per bambini con **piccole immagini inserite in mezzo alle righe di testo** (stile *rebus* o *lettura facilitata*), la sfida tecnica principale è il **posizionamento inline**: ogni figurina deve comportarsi esattamente come una parola, andando a capo automaticamente quando la riga finisce.

| Formato | Libreria Python (Windows) | Immagini in linea col testo | Fedeltà di stampa | Modificabile dopo? | Difficoltà didattica |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **PDF (via ReportLab)** | `reportlab` (100% puro Python) | Ottima (`<img valign="middle"/>` nei paragrafi) | Massima (layout identico ovunque) | No (file finito) | Media-Bassa |
| **HTML stampabile** | Python standard + CSS | Ottima (`<img>` inline con CSS standard) | Alta (stampa da browser) | Sì (modificando l'HTML) | Bassa (molto trasparente) |
| **Word (`.docx`)** | `python-docx` (100% puro Python) | Ottima (`run.add_picture(...)`) | Buona (dipende dai font) | Sì (apribile in Word/LibreOffice) | Bassa |

**Soluzione adottata nel progetto: doppio output `PDF (ReportLab)` + `HTML didattico`.**
- Il **PDF** è il formato finito, pronto da stampare su carta A4 con foto di apertura, testo con figurine allineate e legenda illustrata finale, senza dipendenze esterne su Windows.
- L'**HTML** generato in parallelo è perfetto a scopo didattico per aprire la pagina nel browser e vedere nel codice sorgente come Pablo ha sostituito ogni parola con un tag `<img>`.

---

## 4. Dietro le quinte: come fa Pablo a sostituire gli oggetti con immagini?

Invece di fare ricerche fragili con espressioni regolari, Pablo sfrutta lo **Structured Output (Output Strutturato in JSON)** di Gemini insieme a Pydantic.

```mermaid
flowchart TD
    T["Testo in ingresso"] --> S1["1. Analisi con Gemini (Structured Output JSON)"]
    S1 -->|"Restituisce testo con segnaposto: Il {{gatto}} sale sul {{treno}}"| S2["2. Estrazione lista unica di oggetti"]
    S2 --> S3["3. Creazione o recupero delle mini-immagini (con cache)"]
    S3 -->|"gatto.png, treno.png"| S4["4. Sostituzione dei segnaposto in HTML e ReportLab"]
    S4 --> S5["5. Esportazione in libro_illustrato.html e libro_illustrato.pdf"]
```

### Gestione ibrida delle figurine (`utils/icone.py`)
1. **Modalità `icone` (default, istantanea e gratuita)**: associa a ogni oggetto un'icona PNG ad alta risoluzione (Twemoji) e la salva nella cache locale `output/cache_icone/`.
2. **Modalità `ai` (`--immagini ai`)**: chiede al modello immagini di Gemini (`gemini-3.1-flash-image`) di disegnare una figurina originale in stile acquerello per libro per bambini, salvandola in cache per non rigenerarla due volte.
3. **Fallback offline (Pillow)**: in assenza di rete (o nella demo offline `demo.py`), genera automaticamente piccole illustrazioni locali in PNG per garantire che non ci siano mai immagini mancanti.

---

## 5. Struttura del progetto e percorso in 6 tappe

```text
StorieRebusAI/
├── .env.example              # Modello per GEMINI_API_KEY e opzionale APP_LANG
├── requirements.txt          # Elenco delle librerie Python necessarie
├── README.md                 # Guida rapida in inglese (default su GitHub)
├── mkdocs.yml                # Configurazione documentazione multilingua (MkDocs Material)
├── main.py                   # Orchestratore principale (solo flusso reale con Gemini)
├── demo.py                   # Script separato per la dimostrazione offline senza API key
├── locales/
│   ├── en.json               # Catalogo stringhe UI in inglese
│   └── it.json               # Catalogo stringhe UI in italiano
├── docs/
│   ├── README.it.md          # Guida rapida in italiano
│   ├── study_guide.en.md     # Piano didattico in inglese
│   ├── study_guide.it.md     # Questo documento didattico
│   └── agenti_storybook.jpg  # Illustrazione dei tre agenti
├── agents/
│   ├── __init__.py
│   ├── base.py               # Classe base BaseAgent con il "Narratore a video" condiviso
│   ├── gianni.py             # GianniAgent: foto -> storia stile Rodari
│   ├── wilson.py             # WilsonAgent: testo -> traduzione in inglese
│   └── pablo.py              # PabloAgent: testo -> oggetti -> immagini -> PDF/HTML
├── utils/
│   ├── __init__.py
│   ├── i18n.py               # Localizzazione JSON con rilevamento automatico della lingua OS
│   ├── icone.py              # Gestore ibrido delle figurine (AI / Twemoji / offline + cache)
│   └── pdf_builder.py        # Impaginatore HTML + PDF stampabile (ReportLab)
├── tests/
│   └── test_i18n.py          # Test di integrità dei cataloghi e rilevamento lingua
├── output/                   # Risultati delle esecuzioni reali (`main.py`)
└── output_demo/              # Risultati della demo offline (`demo.py`)
```

### Le 6 tappe didattiche da studiare nel codice
1. **Ambiente e sicurezza** (`requirements.txt`, `.env.example`): isolare il progetto con `.venv` e proteggere la chiave API con `python-dotenv`.
2. **Classe base e narratore** (`agents/base.py`): ereditarietà OOP e output narrativo colorato con `rich`.
3. **Agente Gianni** (`agents/gianni.py`): input multimodale (immagine + testo), *System Instruction* e validazione automatica del limite di 200 parole.
4. **Agente Wilson** (`agents/wilson.py`): *chaining* tra agenti e traduzione creativa dall'italiano all'inglese.
5. **Agente Pablo e impaginazione** (`agents/pablo.py`, `utils/icone.py`, `utils/pdf_builder.py`): *Structured Output* con Pydantic, caching delle immagini e impaginazione inline in HTML + PDF.
6. **Localizzazione, orchestratore e demo separata** (`utils/i18n.py`, `locales/`, `main.py`, `demo.py`): separazione netta tra codice di produzione, simulazione offline e i18n multipiattaforma.

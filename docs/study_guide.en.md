> 🌐 **Language / Lingua:** **English** · [Italiano](study_guide.it.md) · [← Back to README](../README.md)

# Study Guide: The Three Gemini Agents (Gianni, Wilson and Pablo)

![The three agents Gianni, Wilson and Pablo at work](agenti_storybook.jpg)

---

## 1. Project Goal

Build, in **Python** using the official **Google Gemini SDK** (`google-genai`), a small **educational multi-agent system** where three specialized agents collaborate by passing the baton to one another while narrating every step on screen as a live story.

The core ingredients of the project are:

1. **On-Screen Narrator Voice ("Captain's Log")**:
   Each agent has its own name and prints expressive messages in the terminal while working — for example:
   > *"Agent Gianni is observing the photograph with great curiosity..."*
   > *"Agent Pablo is searching with a magnifying glass for every common object name..."*

   For educational purposes, this makes it easy to observe **in real time** when an agent starts, what it is processing, and when it hands the result off to the next colleague.

2. **The Three Protagonists and Their Roles**:

| Agent | Role | Input | Output | Gemini Capability Used |
| :--- | :--- | :--- | :--- | :--- |
| **Gianni** | The Writer | A user-chosen photograph | Short fairy tale (max **200 words**) in Italian, in the style of **Gianni Rodari** | **Multimodality** (image vision + creative writing) |
| **Wilson** | The Translator | Gianni's story | Faithful, playful translation into **English** | **Stylistic translation** (preserving fairy-tale rhythm and tone) |
| **Pablo** | The Illustrator | Story text (IT and/or EN) | **Printable booklet (PDF + HTML)** with common object nouns replaced by small inline images | **Structured Output (JSON)** + icon generation/fetching + layout |

---

## 2. How the Agents Interact (Architecture)

In a multi-agent system it helps to separate **specialized agents** (each focused on a single job) from an **Orchestrator** (`main.py`), the "director" that feeds one agent's output as the next agent's input.

### Data Flow Diagram

```mermaid
flowchart LR
    U["User (Input photo)"] --> O["Orchestrator (main.py)"]
    O -->|"1. Passes photo"| G["Agent Gianni (Rodari-style tale, max 200 words)"]
    G -->|"2. Italian text"| W["Agent Wilson (English translation)"]
    G -->|"3a. IT text"| P["Agent Pablo (Common nouns -> Small images)"]
    W -->|"3b. EN text"| P
    P -->|"4. Page layout"| OUT["Printable bilingual book (PDF + HTML)"]
```

### Step-by-Step Conversation (Sequence Diagram)

```mermaid
sequenceDiagram
    participant U as User
    participant O as Orchestrator
    participant G as Agent Gianni
    participant W as Agent Wilson
    participant P as Agent Pablo

    U->>O: Provides "photo.jpg"
    O->>G: Invent a fairy tale (max 200 words)
    Note over G: Prints on screen: "Agent Gianni is observing the photograph with great curiosity..."
    G-->>O: Returns the Italian story

    O->>W: Translate this story into English
    Note over W: Prints on screen: "Agent Wilson is bravely translating into English..."
    W-->>O: Returns the English story

    O->>P: Turn common object nouns into illustrations
    Note over P: Prints on screen: "Agent Pablo is finding objects and laying out the book..."
    P-->>O: Generates and saves printable HTML and PDF files
    O-->>U: Delivers the final ready-to-print book!
```

---

## 3. Choosing the Output Format for Pablo

For a children's book with **small images embedded directly inside lines of text** (*rebus* / assisted-reading style), the main technical challenge is **inline placement**: each illustration must behave just like a word, wrapping naturally across lines.

| Format | Python Library (Windows) | Inline Images in Text | Print Fidelity | Editable Afterwards? | Learning Curve |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **PDF (via ReportLab)** | `reportlab` (100% pure Python) | Excellent (`<img valign="middle"/>` inside paragraphs) | Maximum (identical layout everywhere) | No (final print file) | Low–Medium |
| **Printable HTML** | Standard Python + CSS | Excellent (inline `<img>` with standard CSS) | High (browser print) | Yes (edit the HTML) | Low (very transparent) |
| **Word (`.docx`)** | `python-docx` (100% pure Python) | Excellent (`run.add_picture(...)`) | Good (depends on fonts) | Yes (Word / LibreOffice) | Low |

**Solution chosen for this project: dual output `PDF (ReportLab)` + `Educational HTML`.**
- The **PDF** is the finished artifact, ready to print on A4 paper with the opening photograph, text with aligned inline illustrations, and a final picture glossary — with zero native dependencies on Windows.
- The parallel **HTML** output is ideal for learning: open it in a browser and inspect the source code to see how Pablo replaced each noun with an `<img>` tag.

---

## 4. Behind the Scenes: How Does Pablo Replace Objects with Images?

Instead of brittle regular-expression matching, Pablo leverages Gemini's **Structured Output (JSON)** together with Pydantic models.

```mermaid
flowchart TD
    T["Input text"] --> S1["1. Gemini analysis (Structured Output JSON)"]
    S1 -->|"Returns text with placeholders: The {{cat}} boards the {{train}}"| S2["2. Extract unique object list"]
    S2 --> S3["3. Generate or fetch small icons (with cache)"]
    S3 -->|"cat.png, train.png"| S4["4. Replace placeholders in HTML and ReportLab"]
    S4 --> S5["5. Export to libro_illustrato.html and libro_illustrato.pdf"]
```

### Hybrid Illustration Strategy (`utils/icone.py`)
1. **`icone` mode (default, instant and free)**: maps each object to a high-resolution PNG icon (Twemoji) and caches it in `output/cache_icone/`.
2. **`ai` mode (`--immagini ai`)**: asks the Gemini image model (`gemini-3.1-flash-image`) to paint an original watercolor spot illustration for children's books, caching it on disk so it is never generated twice.
3. **Offline fallback (Pillow)**: when offline (or in `demo.py`), automatically draws local PNG illustrations so the book never has missing images.

---

## 5. Project Structure and 6-Step Learning Path

```text
StorieRebusAI/
├── .env.example              # Template for configuring your GEMINI_API_KEY and optional APP_LANG
├── requirements.txt          # Required Python dependencies
├── README.md                 # English quick start guide (GitHub default)
├── mkdocs.yml                # Multilingual documentation config (MkDocs Material)
├── main.py                   # Main orchestrator (real Gemini pipeline)
├── demo.py                   # Standalone offline demo (no API key required)
├── locales/
│   ├── en.json               # English UI string catalog
│   └── it.json               # Italian UI string catalog
├── docs/
│   ├── README.it.md          # Italian README
│   ├── study_guide.en.md     # This study guide (English)
│   ├── study_guide.it.md     # Italian study guide
│   └── agenti_storybook.jpg  # Illustration of the three agents
├── agents/
│   ├── __init__.py
│   ├── base.py               # Shared BaseAgent class and terminal narrator
│   ├── gianni.py             # GianniAgent: photo -> Rodari-style story
│   ├── wilson.py             # WilsonAgent: Italian story -> English translation
│   └── pablo.py              # PabloAgent: text -> objects -> icons -> PDF/HTML
├── utils/
│   ├── __init__.py
│   ├── i18n.py               # JSON localization with cross-platform OS language detection
│   ├── icone.py              # Hybrid illustration manager (AI / Twemoji / offline + cache)
│   └── pdf_builder.py        # Printable HTML + PDF book layout builder (ReportLab)
├── tests/
│   └── test_i18n.py          # Catalog integrity and language detection unit tests
├── output/                   # Output of real runs (`main.py`)
└── output_demo/              # Output of offline demo runs (`demo.py`)
```

### The 6 Learning Steps to Explore in the Code
1. **Environment and security** (`requirements.txt`, `.env.example`): isolate dependencies with `.venv` and protect your API key using `python-dotenv`.
2. **Base class and narrator** (`agents/base.py`): OOP inheritance and rich colored narrative output with `rich`.
3. **Agent Gianni** (`agents/gianni.py`): multimodal input (image + text), *System Instruction*, and automatic 200-word limit validation.
4. **Agent Wilson** (`agents/wilson.py`): agent chaining and creative Italian-to-English translation.
5. **Agent Pablo and layout** (`agents/pablo.py`, `utils/icone.py`, `utils/pdf_builder.py`): Pydantic *Structured Output*, image caching, and inline HTML + PDF layout.
6. **Localization, orchestrator, and offline demo** (`utils/i18n.py`, `locales/`, `main.py`, `demo.py`): clean separation between production code, offline simulation, and cross-platform i18n.

> 🌐 **Language / Lingua:** **English** · [Italiano](docs/README.it.md)

# The Three Gemini Agents: Gianni, Wilson and Pablo

An educational **Python** project showing how to coordinate **three Google Gemini-powered agents**, each with a clear role and an on-screen "narrator voice" that describes every step as it runs.

## The Three Agents
- **Gianni** (`agents/gianni.py`): observes a user-provided photograph and invents a short fairy tale (max 200 words) in the style of **Gianni Rodari**.
- **Wilson** (`agents/wilson.py`): receives Gianni's tale and translates it into **English**, preserving its playful children's book tone and rhythm.
- **Pablo** (`agents/pablo.py`): identifies every concrete common object noun in the text (using Gemini's JSON *Structured Output*), replaces them with small inline illustrations, and lays out a **printable bilingual picture book** in **PDF** and **HTML**.

---

## Educational Documentation
Before exploring the code, you can read the full study guide (with an illustration of the three agents, flow/sequence diagrams, and architecture walkthrough):
- [Project study guide (English)](docs/study_guide.en.md) · [Piano didattico (Italiano)](docs/study_guide.it.md)

## Quick Start (Windows PowerShell)

1. **Activate the virtual environment** (already set up in `.venv`):
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

2. **Try the offline demo right away** (separate `demo.py` script, no API key required):
   ```powershell
   python demo.py

   # Force the UI language to English (otherwise auto-detected from your OS)
   python demo.py --lang en
   ```
   You will find the sample illustrated book ready in `output_demo/libro_illustrato.pdf` and `output_demo/libro_illustrato.html`.

3. **Configure your Gemini API key** to run the real AI pipeline on your own photos:
   - Copy `.env.example` to `.env`
   - Set your `GEMINI_API_KEY` (available for free from [Google AI Studio](https://aistudio.google.com/apikey))

4. **Run with your own photograph**:
   ```powershell
   # Fast mode with high-resolution Twemoji icons
   python main.py C:\path\to\your_photo.jpg

   # Creative mode with illustrations drawn by Gemini AI (with automatic disk cache)
   python main.py C:\path\to\your_photo.jpg --immagini ai

   # Include only Italian or only English in the final book
   python main.py C:\path\to\your_photo.jpg --lingua-libro it

   # Force the user interface language (e.g. English or Italian)
   python main.py C:\path\to\your_photo.jpg --lang en
   ```

5. **Or launch the interactive Web App** (FastAPI + live SSE agent log + PDF/HTML preview & download):
   ```powershell
   python web_app.py
   ```
   Then open `http://127.0.0.1:8000` in your browser. You can upload a photo, try **Offline Demo Mode** without an API key, switch language (`English` / `Italiano`), or provide a temporary Gemini API key for the current run.

   To deploy the Web App to **Google Cloud Run** (using the included `Dockerfile` and `deploy_cloud_run.ps1`, which reads `GEMINI_API_KEY` safely from your gitignored `.env`):
   ```powershell
   gcloud auth login
   .\deploy_cloud_run.ps1 -ProjectId "YOUR_GCP_PROJECT_ID"
   ```

### Interface Language (`--lang`)
The interface language (terminal messages, `--help`, HTML/PDF headings) is selected automatically using this precedence order:
1. CLI flag `--lang <code>` (e.g. `--lang en`, `--lang it`, case-insensitive).
2. `APP_LANG` environment variable (can also be set in `.env`).
3. Operating system language (automatically detected on Windows, macOS, and Linux).
4. Default fallback: Italian (`it`).

Translations live in JSON files inside `locales/` (`locales/it.json`, `locales/en.json`): to add a new language, simply create a new `locales/<code>.json` file.

---

## Project Structure (Suggested Reading Order)
0. `docs/study_guide.en.md` / `docs/study_guide.it.md` — Full study guide with diagrams and step-by-step explanations.
1. `agents/base.py` — `BaseAgent` base class, Gemini client setup, and terminal narrator (`rich`).
2. `agents/gianni.py` — Multimodal call (photo + text), *System Instruction*, and 200-word limit validation.
3. `agents/wilson.py` — Agent chaining and creative translation.
4. `agents/pablo.py` — Pydantic/JSON *Structured Output* to extract objects without fragile regexes.
5. `utils/icone.py` — Hybrid illustration manager (`ai`, `icone`, offline fallback with cache).
6. `utils/pdf_builder.py` — Printable illustrated book generator in HTML + PDF (ReportLab).
7. `utils/i18n.py` and `locales/` — JSON-based localization with cross-platform OS language detection.
8. `core/pipeline.py` — Shared story pipeline reused by CLI and Web.
9. `web/` and `web_app.py` — FastAPI web application with SSE live agent streaming and storybook UI.
10. `main.py` — Main CLI orchestrator (real Gemini workflow).
11. `demo.py` — Standalone script for the offline demonstration without an API key.

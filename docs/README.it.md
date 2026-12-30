> 🌐 **Lingua / Language:** [English](../README.md) · **Italiano**

# I Tre Agenti Gemini: Gianni, Wilson e Pablo

Progetto didattico in **Python** che mostra come far collaborare **tre agenti basati su Google Gemini**, ciascuno con un ruolo preciso e una "voce narrante" a video che racconta ogni operazione mentre la esegue.

## I tre agenti
- **Gianni** (`agents/gianni.py`): osserva una fotografia fornita dall'utente e inventa una favola breve (max 200 parole) nello stile di **Gianni Rodari**.
- **Wilson** (`agents/wilson.py`): riceve il racconto di Gianni e lo traduce in **inglese**, mantenendo tono e leggerezza da libro per bambini.
- **Pablo** (`agents/pablo.py`): individua tutti i nomi comuni di oggetti nel testo (usando lo *Structured Output* JSON di Gemini), li sostituisce con piccole immagini in linea e impagina un **libricino bilingue stampabile** in formato **PDF** e **HTML**.

---

## Documentazione didattica
Prima di esplorare il codice, puoi leggere il piano di studio completo (con illustrazione dei tre agenti, diagrammi di flusso/sequenza e spiegazione dell'architettura):
- [Piano didattico del progetto (Italiano)](study_guide.it.md) · [Study Guide (English)](study_guide.en.md)

## Avvio rapido (Windows PowerShell)

1. **Attiva l'ambiente virtuale** (già pronto nella cartella `.venv`):
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

2. **Prova subito la demo offline** (script separato `demo.py`, non richiede chiave API):
   ```powershell
   python demo.py

   # Forza la lingua dell'interfaccia in inglese (altrimenti rilevata dal sistema)
   python demo.py --lang en
   ```
   Troverai il libricino dimostrativo pronto in `output_demo/libro_illustrato.pdf` e `output_demo/libro_illustrato.html`.

3. **Configura la tua chiave Gemini** per usare l'AI vera con le tue foto:
   - Copia `.env.example` in `.env`
   - Inserisci la tua `GEMINI_API_KEY` (ottenibile gratuitamente da [Google AI Studio](https://aistudio.google.com/apikey))

4. **Esegui con una tua foto**:
   ```powershell
   # Modalità veloce con icone Twemoji ad alta risoluzione
   python main.py C:\percorso\della\tua_foto.jpg

   # Modalità creativa con figurine disegnate da Gemini AI (con cache automatica)
   python main.py C:\percorso\della\tua_foto.jpg --immagini ai

   # Solo italiano oppure solo inglese nel libro finale
   python main.py C:\percorso\della\tua_foto.jpg --lingua-libro it

   # Forza la lingua dell'interfaccia utente (es. inglese o italiano)
   python main.py C:\percorso\della\tua_foto.jpg --lang en
   ```

5. **Oppure avvia la Web App interattiva** (FastAPI + diario live via SSE + anteprima e download PDF/HTML):
   ```powershell
   python web_app.py
   ```
   Poi apri `http://127.0.0.1:8000` nel browser. Puoi caricare una foto, provare la **Modalità Demo Offline** senza API key, cambiare lingua (`English` / `Italiano`) oppure inserire una chiave API temporanea solo per la singola generazione.

   Per pubblicare la Web App su **Google Cloud Run** (usando il `Dockerfile` e lo script `deploy_cloud_run.ps1`, che legge `GEMINI_API_KEY` dal file locale `.env` ignorato da git):
   ```powershell
   gcloud auth login
   .\deploy_cloud_run.ps1 -ProjectId "IL_TUO_GCP_PROJECT_ID"
   ```

### Lingua dell'interfaccia (`--lang`)
La lingua dell'interfaccia (messaggi in console, `--help`, intestazioni HTML/PDF) viene selezionata automaticamente con questo ordine di precedenza:
1. Opzione da riga di comando `--lang <codice>` (es. `--lang it`, `--lang en`, case-insensitive).
2. Variabile d'ambiente `APP_LANG` (impostabile anche nel file `.env`).
3. Lingua del sistema operativo (rilevata automaticamente su Windows, macOS e Linux).
4. Fallback predefinito: italiano (`it`).

Le traduzioni risiedono nei file JSON nella cartella `locales/` (`locales/it.json`, `locales/en.json`): per aggiungere una nuova lingua è sufficiente creare un nuovo file `locales/<codice>.json`.

---

## Struttura del progetto (da leggere in ordine didattico)
0. `docs/study_guide.it.md` / `docs/study_guide.en.md` — Piano didattico completo con diagrammi e spiegazione passo passo.
1. `agents/base.py` — Classe base `BaseAgent`, collegamento a Gemini e narratore a video (`rich`).
2. `agents/gianni.py` — Chiamata multimodale (foto + testo), *System Instruction* e controllo delle 200 parole.
3. `agents/wilson.py` — *Chaining* tra agenti e traduzione creativa.
4. `agents/pablo.py` — *Structured Output* Pydantic/JSON per individuare gli oggetti senza regex fragili.
5. `utils/icone.py` — Gestione ibrida delle figurine (`ai`, `icone`, fallback offline con cache).
6. `utils/pdf_builder.py` — Generazione del libro illustrato stampabile in HTML + PDF (ReportLab).
7. `utils/i18n.py` e `locales/` — Localizzazione basata su file JSON con rilevamento automatico della lingua di sistema.
8. `core/pipeline.py` — Pipeline condivisa tra CLI e Web App.
9. `web/` e `web_app.py` — Applicazione web FastAPI con streaming live SSE e interfaccia storybook.
10. `main.py` — Orchestratore CLI principale (solo flusso reale con Gemini).
11. `demo.py` — Script separato per la dimostrazione offline senza API key.

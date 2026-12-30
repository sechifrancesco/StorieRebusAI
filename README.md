# I Tre Agenti Gemini: Gianni, Wilson e Pablo

Progetto didattico in **Python** che mostra come far collaborare **tre agenti basati su Google Gemini**, ciascuno con un ruolo preciso e una "voce narrante" a video che racconta ogni operazione mentre la esegue.

## I tre agenti
- **Gianni** (`agents/gianni.py`): osserva una fotografia fornita dall'utente e inventa una favola breve (max 200 parole) nello stile di **Gianni Rodari**.
- **Wilson** (`agents/wilson.py`): riceve il racconto di Gianni e lo traduce in **inglese**, mantenendo tono e leggerezza da libro per bambini.
- **Pablo** (`agents/pablo.py`): individua tutti i nomi comuni di oggetti nel testo (usando lo *Structured Output* JSON di Gemini), li sostituisce con piccole immagini in linea e impagina un **libricino bilingue stampabile** in formato **PDF** e **HTML**.

---

## Documentazione didattica
Prima di esplorare il codice, puoi leggere il piano di studio completo (con illustrazione dei tre agenti, diagrammi di flusso/sequenza e spiegazione dell'architettura):
- [Piano didattico del progetto](docs/piano_didattico_agenti.md)

## Avvio rapido (Windows PowerShell)

1. **Attiva l'ambiente virtuale** (già pronto nella cartella `.venv`):
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

2. **Prova subito la demo offline** (script separato `demo.py`, non richiede chiave API):
   ```powershell
   python demo.py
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
   ```

---

## Struttura del progetto (da leggere in ordine didattico)
0. `docs/piano_didattico_agenti.md` — Piano didattico completo con diagrammi e spiegazione passo passo.
1. `agents/base.py` — Classe base `AgenteBase`, collegamento a Gemini e narratore a video (`rich`).
2. `agents/gianni.py` — Chiamata multimodale (foto + testo), *System Instruction* e controllo delle 200 parole.
3. `agents/wilson.py` — *Chaining* tra agenti e traduzione creativa.
4. `agents/pablo.py` — *Structured Output* Pydantic/JSON per individuare gli oggetti senza regex fragili.
5. `utils/icone.py` — Gestione ibrida delle figurine (`ai`, `icone`, fallback offline con cache).
6. `utils/pdf_builder.py` — Generazione del libro illustrato stampabile in HTML + PDF (ReportLab).
7. `main.py` — Orchestratore principale (solo flusso reale con Gemini).
8. `demo.py` — Script separato per la dimostrazione offline senza API key.

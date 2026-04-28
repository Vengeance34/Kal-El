# NeoJarvis

Python-first AI OS assistant. CLI-only (for now).

## Stack
- **LLM**: Groq (Llama 3.3 / Mixtral)
- **STT** (optional): Groq Whisper
- **TTS** (optional): Piper
- **Memory**: Qdrant (Docker) + BGE-M3 local embeddings
- **Scheduler**: APScheduler
- **Automation**: Python + Playwright + PyAutoGUI

## Setup

### 1. Install deps
```bash
cd neojarvis
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

### 2. Qdrant (Docker)
```bash
docker run -d -p 6333:6333 -v qdrant_storage:/qdrant/storage qdrant/qdrant
```

### 3. Embedding model
Drop your downloaded **BGE-M3** into `neojarvis/models/bge-m3/` so the folder contains
`config.json`, `pytorch_model.bin` (or safetensors), `tokenizer.json`, etc.

### 4. Env vars
```bash
cp .env.example .env
# edit .env — at minimum set GROQ_API_KEY
```

### 5. Run
```bash
python -m neojarvis.main
```

## Usage

```
you > open chrome
neo > Opened chrome.exe.

you > search Tesla stock price
neo > Searching: Tesla stock price

you > remind me in 10 minutes to stretch
neo > Reminder set in 10 minutes.

you > remember that I prefer dark mode
neo > Noted.

you > what do you remember about my preferences
neo > Memory:
      - I prefer dark mode

you > cpu usage
neo > CPU 12% | RAM 54% (...)

you > explain async vs threads in one line
neo > <chat reply>
```

## Project layout
```
neojarvis/
├── main.py            # CLI loop
├── config.py          # env-backed config
├── core/
│   ├── llm.py         # Groq client
│   ├── memory.py      # Qdrant + BGE-M3
│   ├── router.py      # intent routing
│   ├── scheduler.py   # APScheduler reminders
│   └── voice.py       # optional STT/TTS
├── automation/
│   ├── apps.py        # launch apps
│   ├── browser.py     # search / open URL / Playwright
│   ├── files.py       # open paths, find files
│   └── system.py      # status, lock, shutdown
└── models/bge-m3/     # <-- drop model files here
```

## Roadmap
- [ ] Wake-word listener (OpenWakeWord) → voice loop
- [ ] Habit AI (9am suggestions)
- [ ] Multi-agent dispatch (coder / browser / file)
- [ ] Screen OCR + vision

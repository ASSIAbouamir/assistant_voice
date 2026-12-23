# Guardian AI, a multi-agent desktop assistant

[![CI](https://github.com/ASSIAbouamir/assistant_voice/actions/workflows/ci.yml/badge.svg)](https://github.com/ASSIAbouamir/assistant_voice/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![PyQt5](https://img.shields.io/badge/interface-PyQt5-green)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey)

A voice and text assistant for Windows. A central orchestrator sends each request to a specialised agent: files, system, e-mail, vision, projects and more. [Version française](README.fr.md)

![Guardian AI interface](assistant_gui.png)

## Features

- Voice or typed commands, with spoken answers
- Request planning with a local LLM (Ollama), or keyword rules when it is not running
- Agents that share events through a common bus, shown live in the interface
- Command memory and user profile encrypted on disk
- Permission checks before sensitive commands

## Architecture

```mermaid
flowchart TD
    U[Voice or text] --> G[PyQt5 interface]
    G --> O[Orchestrator]
    O --> S{Security check}
    S --> A1[System, Performance, Recovery]
    S --> A2[File, Project, Architect]
    S --> A3[Automation, Vision, Operator]
    S --> A4[Personal, Emotional, Memory]
    O <--> L[Ollama or Groq]
    A4 <--> D[(Local files)]
```

| Path | Role |
| --- | --- |
| `run.py` | Main application |
| `core/` | Orchestrator, event bus, security, memory |
| `agents/` | Specialised agents |
| `voice/`, `personality/`, `autonomy/` | Speech, tone, proactive behaviour |
| `Sidi-Darija/` | Tools to prepare a Moroccan Darija voice dataset |
| `main1.py`, `test.py` | Earlier versions, kept for reference |

## Quick start

Requires Windows, Python 3.10 or later and a microphone.

```bash
git clone https://github.com/ASSIAbouamir/assistant_voice.git
cd assistant_voice
pip install -r requirements.txt
copy .env.example .env
python run.py
```

All API keys in `.env` are optional. Fill in only the services you use. For local planning, install [Ollama](https://ollama.com) and run `ollama run llama3`.

## Security

- Never publish `.env`, `guardian.key` or the personal JSON files. They are listed in `.gitignore`.
- The activity graph, `digital_twin_memory.json`, is stored without encryption.
- The assistant can run system commands and change files. Read a command before you approve it.
- The command filter blocks a short list of known dangerous patterns. It does not replace your attention.

## Tests

```bash
pip install pytest ruff cryptography
ruff check .
pytest
```

The tests cover the encryption of local data and check that no credential is written in the code. The interface and voice features are not tested automatically.

## Author

**Assia Bouamir** · [GitHub](https://github.com/ASSIAbouamir) · [LinkedIn](https://www.linkedin.com/in/assiabouamir)

No license has been chosen yet, so all rights are reserved for now.

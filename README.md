# AquaEquity 🌊

**AI-Powered Water Distribution Management System**  
Built for Indian municipal corporations to ensure equitable water access across all wards.

**Tech:** Electron + FastAPI + Isolation Forest ML + Gemini AI  
**SDGs:** SDG 6 · SDG 10 · SDG 3

---

## Quick Start (Windows)

1. Install [Node.js](https://nodejs.org) and [Python 3.9+](https://python.org)
2. Install Python dependencies:
   ```
   pip install -r backend/requirements.txt
   ```
3. Set your Gemini API key:
   - Copy `.env.example` → `.env`
   - Paste your Gemini key in `.env`
4. Double-click `SETUP-AND-RUN.bat`

## Build Installer

Double-click `BUILD-EXE.bat` — outputs to `dist/`

## Project Structure

```
├── main.js              # Electron entry point
├── aquaequity.html      # Frontend UI
├── package.json         # Node config
├── backend/
│   ├── main.py          # FastAPI server (ML + Gemini)
│   └── requirements.txt # Python deps
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `GEMINI_API_KEY` | Your Google Gemini API key |

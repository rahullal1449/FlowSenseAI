# FlowSenseAI

**Understand Your Cycle. Understand Your Health.**

FlowSenseAI is a full-stack, privacy-first women's menstrual health monitoring platform built with **FastAPI**, **Scikit-learn**, **MongoDB Atlas**, and a responsive **HTML / CSS / JavaScript** frontend enhanced with interactive **Three.js** 3D visuals.

---

## Core Modules & Capabilities

1. **Smart Cycle Tracker**: Period start/end date logging, automatic cycle length and period duration calculations, interactive monthly calendar, overlap/completeness validation, current cycle phase estimation, and estimated ovulation/fertile windows.
2. **Explainable ML Prediction Engine**:
   - Never assumes a fixed 28-day cycle when personal history is missing.
   - Uses a personalized statistical baseline for `1–3` completed intervals.
   - Evaluates `LinearRegression` and `RandomForestRegressor` against the statistical baseline using chronological holdout splits (**MAE** & **RMSE**) once `4+` valid intervals exist.
   - Reports transparent uncertainty margins and stores prediction history in MongoDB Atlas.
3. **Intelligent Symptom Tracker**: Log cramps, headache, fatigue, bloating, acne, mood changes, energy levels, and PCOS observations with `1–5` severity, recurring phase correlations, monthly severity charts, and 30-day historical comparisons.
4. **Personalized Wellness & Medication Insights**: Cycle-phase and symptom-aware educational guidance (nutrition, hydration, sleep, gentle movement), plus daily medication, supplement, and hydration tracking (`Iron`, `Vitamin D`, pain relief, etc.) with routine-vs-comfort pattern summaries.
5. **PCOS Awareness & Educational Screening**: Interactive self-assessment checklist, cycle-irregularity indicators from logged intervals, self-reported observation logs, and guidance on when to seek clinical care (strictly non-diagnostic).
6. **Health Analytics & Doctor-Visit Summary Mode**: Monthly summaries, cycle variability & symptom frequency charts, **1-Page Printable Doctor-Visit Clinical Brief** (last 6 cycles, stats, top symptoms, medications, PCOS notes), and JSON/CSV data exports.
7. **Safety & SOS Care Circle**: Store up to **3 trusted emergency contacts** (Priority `1–3`), trigger SOS alerts (optional Twilio SMS or 1-tap device `sms:` / `tel:` / WhatsApp handoff), and receive non-diagnostic **"When to Seek Urgent Care"** prompts for `5/5` severe symptoms or bleeding `>8` days.

---

## Project Structure

```text
FlowSenseAI/
├── frontend/
│   ├── index.html          # Landing page with Three.js 3D lotus & cycle ring
│   ├── auth.html           # Sign In & Registration
│   ├── app.html            # Protected dashboard & modules
│   ├── assets/             # Custom women's wellness editorial illustrations
│   ├── css/styles.css      # Design system, high-contrast theme & print styles
│   └── js/
│       ├── api.js          # Fetch API client with JWT refresh
│       ├── charts.js       # SVG radial cycle ring & trend charts
│       ├── icons.js        # Inline Lucide & lotus SVG icons
│       ├── motion.js       # Scroll reveals & count-up animations
│       ├── scene3d.js      # Three.js women's health 3D sculpture + Canvas 2D fallback
│       ├── landing.js
│       ├── auth.js
│       └── app.js
└── ml-backend/
    ├── main.py             # FastAPI app & lifespan
    ├── config.py           # Environment configuration
    ├── requirements.txt
    ├── .env.example
    ├── database/           # MongoDB Atlas connection, collections, indexes, serializers
    ├── schemas/            # Pydantic validation models
    ├── routes/             # REST API routers
    ├── services/           # Business logic, ML engine & safety services
    ├── model/              # Serialized joblib model directory
    ├── scripts/            # SQLite-to-MongoDB migration & demo user seed scripts
    └── tests/              # Pytest automated test suite
```

---

## Quick Start (macOS / Linux)

1. **Create and activate a Python virtual environment**:
   ```bash
   cd ml-backend
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. **Configure environment variables**:
   ```bash
   cp .env.example .env
   ```
   Edit `ml-backend/.env` with your `MONGODB_URI`, `MONGODB_DATABASE=flowsense`, and a strong `JWT_SECRET_KEY`.
3. **(Optional) Seed a demo user account for testing**:
   ```bash
   python scripts/seed_demo_user.py
   ```
4. **Run the FastAPI backend (serves both API and frontend at `http://127.0.0.1:8000`)**:
   ```bash
   uvicorn main:app --host 127.0.0.1 --port 8000 --reload
   ```
5. **Open in browser**:
   Visit `http://127.0.0.1:8000/` for the landing page or `http://127.0.0.1:8000/docs` for Swagger API docs.

## Quick Start (Windows PowerShell)

```powershell
cd ml-backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Edit .env with your MONGODB_URI and JWT_SECRET_KEY
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

If serving `frontend/` separately on Windows (e.g., VS Code Live Server on port `5500`):
```powershell
cd ..\frontend
py -3 -m http.server 5500
```
Ensure `http://127.0.0.1:5500` is listed in `CORS_ORIGINS` inside `ml-backend/.env`.

---

## Testing

```bash
ml-backend/.venv/bin/pytest ml-backend/tests -v
```

See [ml-backend/README.md](ml-backend/README.md) for detailed MongoDB Atlas setup, database schema documentation, ML evaluation details, and production deployment instructions.

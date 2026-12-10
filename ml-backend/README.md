# FlowSenseAI Backend & ML Architecture

FastAPI backend powered exclusively by **MongoDB Atlas** (`pymongo`), **Pydantic v2**, **PyJWT**, **bcrypt**, and **Scikit-learn**.

---

## 1. MongoDB Atlas Setup Guide

1. **Create a MongoDB Atlas Account**: Sign up at [cloud.mongodb.com](https://www.mongodb.com/atlas).
2. **Create a Cluster**: Deploy an M0 Free Tier (or dedicated) cluster in your preferred region.
3. **Create a Database User**:
   - Under *Database Access*, create a user with **readWrite** permission scoped specifically to the `flowsense` database (least privilege).
4. **Configure Network Access**:
   - Under *Network Access*, allow only your development IP or production backend egress IPs (avoid `0.0.0.0/0` in production).
5. **Obtain Connection URI**:
   - Click *Connect -> Drivers -> Python* and copy the `mongodb+srv://...` connection string.
6. **Configure `ml-backend/.env`**:
   ```env
   MONGODB_URI=mongodb+srv://<username>:<password>@<cluster>.mongodb.net/?retryWrites=true&w=majority&appName=FlowSenseAI
   MONGODB_DATABASE=flowsense
   JWT_SECRET_KEY=<generate-64-char-random-secret>
   APP_ENV=development
   CORS_ORIGINS=http://127.0.0.1:8000,http://localhost:8000
   ```
7. **Verify Connection & Initialize Indexes**:
   - Starting the backend runs `connect_to_mongo()` inside FastAPI's `lifespan`, pings Atlas (`admin.command("ping")`), and initializes all unique and compound indexes via `database/indexes.py`.
   - Check `GET http://127.0.0.1:8000/api/health` -> `{"status": "ok", "database": "connected", ...}`.

---

## 2. MongoDB Collections & Indexes

| Collection | Purpose | Key Indexes |
| :--- | :--- | :--- |
| `users` | Account credentials (`password_hash` via bcrypt) & profile | Unique `email` (`idx_users_email_unique`) |
| `cycle_records` | Period start/end dates, calculated `cycle_length`, `period_duration`, quality flags | `(user_id, period_start_date)`, `(user_id, created_at)` |
| `symptom_records` | Daily symptoms, severity `1-5`, auto-matched `cycle_id` & estimated phase | `(user_id, recorded_date)`, `(user_id, cycle_id)` |
| `predictions` | Historical cycle predictions, uncertainty info, MAE/RMSE metrics | `(user_id, generated_at)` |
| `wellness_logs` | Hydration, sleep, nutrition, gentle movement, self-care logs | `(user_id, recorded_date)` |
| `user_preferences` | Notification, dashboard, and privacy preferences | Unique `user_id` (`idx_preferences_user_unique`) |
| `model_metadata` | Non-PII ML model version, algorithm, and evaluation metrics | `(model_name, model_version)` |
| `emergency_contacts` | Up to 3 trusted SOS contacts per user (`priority 1-3`) | `(user_id, priority)` |
| `sos_alerts` | Triggered SOS alert log, delivery mode, and handoff metadata | `(user_id, triggered_at)` |
| `medication_logs` | Daily supplement, medication, pain-relief, and hydration logs | `(user_id, taken_date)` |

---

## 3. Machine Learning Architecture (`services/ml_engine.py`)

- **Insufficient History (`0` completed cycle intervals)**: Returns `status: "insufficient_data"` with no fabricated 28-day prediction.
- **Statistical Baseline (`1-3` valid intervals, `15-90` days)**: Computes recency-weighted moving average and spread-based uncertainty margin (`+/-` days).
- **Regression & Evaluation (`>= 4` valid intervals)**:
  - Builds chronological lag features (`lag_1`, `lag_2`, `rolling_mean_3`, `rolling_std_3`, `step_index`).
  - Splits chronologically (no data leakage) into train/test slices.
  - Evaluates **LinearRegression** and **RandomForestRegressor** using **MAE** and **RMSE**.
  - Compares against the statistical baseline MAE and selects the lower-error approach—never forcing a complex model when a baseline performs better.

---

## 4. API Endpoints

- **Health**: `GET /api/health`
- **Auth & Account**:
  - `POST /api/auth/register`
  - `POST /api/auth/login`
  - `POST /api/auth/refresh`
  - `GET /api/auth/me`, `PUT /api/auth/me`
  - `GET /api/auth/preferences`, `PUT /api/auth/preferences`
  - `GET /api/auth/export`, `DELETE /api/auth/account`
- **Cycles**: `POST /api/cycles`, `GET /api/cycles`, `GET /api/cycles/{cycle_id}`, `PUT /api/cycles/{cycle_id}`, `DELETE /api/cycles/{cycle_id}`
- **Symptoms**: `POST /api/symptoms`, `GET /api/symptoms`, `PUT /api/symptoms/{symptom_id}`, `DELETE /api/symptoms/{symptom_id}`
- **Predictions**: `POST /api/predictions/generate`, `GET /api/predictions`, `GET /api/predictions/latest`
- **Wellness**: `GET /api/wellness`, `POST /api/wellness`, `GET /api/wellness/summary`
- **Safety, SOS & Medications**:
  - `GET /api/sos/contacts`, `POST /api/sos/contacts`, `PUT /api/sos/contacts/{contact_id}`, `DELETE /api/sos/contacts/{contact_id}`
  - `POST /api/sos/trigger`, `GET /api/sos/alerts`
  - `GET /api/safety/red-flags`
  - `GET /api/medications`, `POST /api/medications`, `DELETE /api/medications/{med_id}`
- **Analytics & Reports**: `GET /api/analytics/dashboard`, `GET /api/analytics/cycles`, `GET /api/analytics/symptoms`, `GET /api/reports/summary`, `GET /api/reports/doctor-summary`, `GET /api/reports/export?format=json|csv`
- **Health Insights**: `POST /api/health-insights`

---

## 5. SQLite Migration Utility

If migrating legacy SQLite data into MongoDB Atlas:

```bash
ml-backend/.venv/bin/python ml-backend/scripts/migrate_sqlite_to_mongo.py --sqlite-path /path/to/legacy.db
```

The script is idempotent, preserves `user_id` and `cycle_id` relationships, recalculates cycle lengths, and verifies source vs. migrated counts without logging sensitive health notes or password hashes.

---

## 6. Production Deployment Notes

- Set `APP_ENV=production` and a strong 32+ character `JWT_SECRET_KEY`.
- Set `CORS_ORIGINS` strictly to your HTTPS frontend origins.
- Run with multiple workers behind an HTTPS reverse proxy (e.g. Nginx/Cloud Run/Render):
  ```bash
  uvicorn main:app --host 0.0.0.0 --port 8000 --workers 2
  ```
- Note: MongoDB Atlas connections use TLS (`certifi` CA bundle) automatically for `mongodb+srv://` URIs.

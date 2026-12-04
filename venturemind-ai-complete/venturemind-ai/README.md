# VENTUREMIND AI

**Startup Validation & Market Simulation Engine — Test before you invest.**

A full-stack hackathon MVP based on the Flynn Riders project brief. The app brings together startup assumptions, market-demand scenarios, financial projections, risk analysis, Monte Carlo simulation and AI explanations.

## What is implemented

### Frontend
- React + TypeScript + Vite single-page application
- Bright ivory/white visual system with warm orange, teal, blue and lilac accents
- Dashboard, Market Intelligence, Financial Simulator and Risk & Strategy Lab
- Editable startup assumptions and simulation iteration controls
- Scenario comparison (10th, 50th and 90th percentiles)
- Interactive 3D Plotly scatter plot (demand, revenue, profit)
- Profit distribution, 12-month planning path and sensitivity analysis
- Recent simulation history and CSV export
- Responsive desktop/mobile layout

### Backend
- FastAPI REST API with interactive Swagger docs
- NumPy Monte Carlo engine, 1,000–100,000 iterations
- Three module routes: `market`, `financial`, `risk`
- Module-specific market, financial and risk metrics derived from shared simulation samples
- SQLite persistence by default; PostgreSQL URL supported
- 36-row illustrative India sector/city dataset
- Gemini API integration when configured, with a local explainable fallback
- Simulation history, single-simulation retrieval and CSV export endpoints

## Requirements
- Python 3.10 or newer
- Node.js 20 or newer (Node 22 recommended)
- npm

## Run on Windows (VS Code)

1. Download and extract this project ZIP.
2. Open VS Code → **File → Open Folder** → select the `venturemind-ai` folder.
3. Open the VS Code terminal: **Terminal → New Terminal**.
4. Start the backend by double-clicking `start-backend.bat`, or run it in a terminal:

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

5. Open a second terminal and start the frontend:

```powershell
cd frontend
npm install
npm run dev
```

6. Open **http://localhost:5173** in your browser.
7. Backend API documentation: **http://localhost:8000/docs**.
8. Backend health check: **http://localhost:8000/api/health**.

You can also run `start-venturemind.ps1` from PowerShell to open both processes in separate terminal windows. If Windows blocks the script, use the two-terminal instructions above.

## Run on macOS / Linux

Terminal 1:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

Terminal 2:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## Enable Gemini AI

1. Create a Gemini API key in Google AI Studio.
2. Open `backend/.env` (created from `.env.example`).
3. Set `GEMINI_API_KEY=your_key_here`.
4. Restart the backend.

Without a key, the AI insight panel still works using a deterministic local explanation. Never commit `.env` or expose your API key in frontend code.

## PostgreSQL (optional)

The default database is SQLite, so no database server is needed for local development. To use PostgreSQL, create a database and set this in `backend/.env`:

```env
DATABASE_URL=postgresql+psycopg://username:password@localhost:5432/venturemind
```

Restart FastAPI after changing the URL.

## GitHub: upload this project

In VS Code terminal, from the extracted project root:

```bash
git init
git add .
git commit -m "Build VentureMind AI full-stack MVP"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/venturemind-ai.git
git push -u origin main
```

Create an empty repository named `venturemind-ai` on GitHub first. Do not upload `.env`, `.venv`, `node_modules`, database files or API keys.

To clone later:

```bash
git clone https://github.com/YOUR_USERNAME/venturemind-ai.git
cd venturemind-ai
```

Then repeat the backend and frontend setup steps.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Backend status |
| GET | `/api/dashboard` | Dashboard metrics and recent history |
| GET | `/api/market-data` | Illustrative India startup dataset |
| POST | `/api/simulate/market` | Market-demand Monte Carlo simulation |
| POST | `/api/simulate/financial` | Financial Monte Carlo simulation |
| POST | `/api/simulate/risk` | Risk Monte Carlo simulation |
| GET | `/api/history` | Recent simulation results |
| GET | `/api/simulations/{id}` | Retrieve a saved simulation |
| GET | `/api/simulations/{id}/csv` | Export a saved simulation to CSV |
| POST | `/api/ai-insights` | Gemini or local AI-style explanation |

## Dataset and model limitations

The bundled 36-row dataset is **synthetic and illustrative**, not a live or verified market dataset. It exists so the demo has data to explore immediately. Replace it with properly licensed and validated sources before using the product for real business decisions.

The Monte Carlo engine samples customer demand, selling-price variation and operating-cost variation from configurable assumptions. The 12-month projection is an expected-value planning path with a simple illustrative growth assumption; it is not a separate 12-month stochastic forecast. Sensitivity values are correlations with simulated profit, not causal effects. AI output is decision support, not a guarantee or investment recommendation.

This is a complete runnable MVP foundation, not a production SaaS release. Before public launch, add authentication, per-user data isolation, database migrations, rate limiting, monitoring, secret management, automated tests, validated live data connectors and a production deployment pipeline.

## Suggested deployment path

- Frontend: Vercel or Netlify
- Backend: Render, Railway or a comparable Python hosting service
- Database: managed PostgreSQL
- Configure the frontend API base/proxy for the deployed backend and set environment variables in the hosting provider dashboard.

For a public deployment, enable HTTPS, restrict CORS to the deployed frontend domain and keep Gemini credentials server-side.

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Optional
import numpy as np
import pandas as pd
import os, json, uuid, csv, io
from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./venturemind.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)

app = FastAPI(title="VentureMind AI API", version="1.0.0",
              description="Startup validation and Monte Carlo simulation API")
allowed_origins = [origin.strip() for origin in os.getenv(
    "FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware, allow_origins=allowed_origins,
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"]
)

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

with engine.begin() as conn:
    conn.execute(text("""CREATE TABLE IF NOT EXISTS simulations (
        id TEXT PRIMARY KEY, module TEXT NOT NULL, idea TEXT NOT NULL,
        created_at TEXT NOT NULL, payload TEXT NOT NULL
    )"""))

class StartupInput(BaseModel):
    idea: str = Field(default="Sustainable grocery delivery", min_length=2, max_length=160)
    industry: str = "Consumer & Retail"
    city: str = "Chennai"
    initial_budget: float = Field(default=1500000, gt=0)
    product_price: float = Field(default=499, gt=0)
    expected_customers: int = Field(default=1200, gt=0)
    monthly_marketing: float = Field(default=100000, ge=0)
    fixed_cost: float = Field(default=180000, ge=0)
    variable_cost_pct: float = Field(default=42, ge=0, le=95)
    demand_volatility: float = Field(default=22, ge=1, le=80)
    iterations: int = Field(default=10000, ge=1000, le=100000)

def percentile(a, p): return float(np.percentile(a, p))
def money(x): return round(float(x), 2)

def run_simulation(data: StartupInput, module: str):
    n = data.iterations
    rng = np.random.default_rng()
    demand = np.maximum(0, rng.normal(data.expected_customers, data.expected_customers * data.demand_volatility / 100, n))
    price_factor = np.clip(rng.normal(1, .08, n), .65, 1.35)
    cost_factor = np.clip(rng.normal(1, .07, n), .75, 1.35)
    customers = demand * rng.lognormal(mean=-0.5 * .16**2, sigma=.16, size=n)
    # Each module stresses the shared engine differently while retaining a common
    # set of comparable financial outputs.
    if module == "market":
        competition_factor = rng.triangular(0.82, 0.98, 1.08, n)
        customers *= competition_factor
    elif module == "risk":
        shock = rng.random(n) < 0.12
        customers = customers * np.where(shock, 0.68, 1.0)
        cost_factor = cost_factor * np.where(shock, 1.24, 1.0)
    revenue = customers * data.product_price * price_factor
    variable = revenue * (data.variable_cost_pct / 100) * cost_factor
    monthly_cost = variable + data.fixed_cost + data.monthly_marketing
    profit = revenue - monthly_cost
    annual_profit = profit * 12
    cash_runway = np.divide(data.initial_budget, np.maximum(monthly_cost - revenue, 1),
                            out=np.full(n, 120.0), where=(monthly_cost > revenue))
    break_even_customers = (data.fixed_cost + data.monthly_marketing) / max(
        data.product_price * (1 - data.variable_cost_pct / 100), 1)
    loss_probability = float(np.mean(profit < 0) * 100)
    success_probability = float(np.mean(annual_profit > data.initial_budget * .20) * 100)

    # Three scenario summaries are all derived from the same simulated distribution.
    scenarios = [
        {"name": "Conservative", "revenue": money(percentile(revenue, 10)*12),
         "profit": money(percentile(annual_profit, 10)), "customers": int(percentile(customers,10))},
        {"name": "Base case", "revenue": money(percentile(revenue, 50)*12),
         "profit": money(percentile(annual_profit, 50)), "customers": int(percentile(customers,50))},
        {"name": "Upside", "revenue": money(percentile(revenue, 90)*12),
         "profit": money(percentile(annual_profit, 90)), "customers": int(percentile(customers,90))}
    ]

    # Downsample points for browser-friendly 3D scatter plot.
    idx = rng.choice(n, size=min(900, n), replace=False)
    points = [{"demand": round(float(customers[i]), 1),
               "revenue": round(float(revenue[i]), 1),
               "profit": round(float(profit[i]), 1)} for i in idx]
    hist, edges = np.histogram(profit, bins=24)
    distribution = [{"range": round(float((edges[i]+edges[i+1])/2),0), "count": int(hist[i])}
                    for i in range(len(hist))]
    # A compact 12-month expected-value runway projection. This is a planning
    # path, separate from the per-month randomized distribution above.
    monthly_projection = []
    opening_cash = data.initial_budget
    for month in range(1, 13):
        growth = 1 + (0.012 * (month - 1))
        month_revenue = float(np.mean(revenue)) * growth
        month_cost = float(np.mean(monthly_cost)) * (1 + 0.004 * (month - 1))
        month_profit = month_revenue - month_cost
        opening_cash += month_profit
        monthly_projection.append({"month": f"M{month}", "revenue": money(month_revenue),
                                   "cost": money(month_cost), "profit": money(month_profit),
                                   "cash_balance": money(opening_cash)})

    # Rank approximate drivers by absolute correlation with simulated profit.
    driver_matrix = {
        "Customer demand": customers,
        "Selling price": np.full(n, data.product_price) * price_factor,
        "Operating cost pressure": cost_factor,
        "Variable cost ratio": np.full(n, data.variable_cost_pct)
    }
    sensitivity = []
    for label, values in driver_matrix.items():
        corr = float(np.corrcoef(values, profit)[0, 1]) if np.std(values) > 0 and np.std(profit) > 0 else 0.0
        sensitivity.append({"driver": label, "impact": round(corr * 100, 1), "direction": "positive" if corr >= 0 else "negative"})
    sensitivity.sort(key=lambda x: abs(x["impact"]), reverse=True)

    result = {
        "id": str(uuid.uuid4()), "module": module, "idea": data.idea,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "iterations": n, "scenarios": scenarios,
        "metrics": {
            "expected_monthly_revenue": money(np.mean(revenue)),
            "expected_monthly_profit": money(np.mean(profit)),
            "profit_p10": money(percentile(profit,10)),
            "profit_p50": money(percentile(profit,50)),
            "profit_p90": money(percentile(profit,90)),
            "loss_probability": round(loss_probability,2),
            "success_probability": round(success_probability,2),
            "break_even_customers": int(np.ceil(break_even_customers)),
            "estimated_runway_months": round(float(np.median(cash_runway)),1)
        },
        "points": points, "distribution": distribution,
        "monthly_projection": monthly_projection,
        "sensitivity": sensitivity,
        "module_analysis": {
            "market": {
                "module_method": "Demand distribution with competitive share pressure",
                "estimated_monthly_customers_p10": int(percentile(customers, 10)),
                "estimated_monthly_customers_p50": int(percentile(customers, 50)),
                "estimated_monthly_customers_p90": int(percentile(customers, 90)),
                "expected_monthly_revenue": money(np.mean(revenue)),
                "demand_volatility_pct": data.demand_volatility,
                "market_signal": "Demand assumptions need validation with customer interviews and paid pilots."
            },
            "financial": {
                "module_method": "Revenue, variable-cost and operating-cost uncertainty",
                "gross_margin_pct": round((1 - data.variable_cost_pct / 100) * 100, 1),
                "monthly_burn_if_loss_making": money(max(0, -float(np.mean(profit)))),
                "annualized_expected_profit": money(float(np.mean(profit)) * 12),
                "cash_after_12_months": money(opening_cash)
            },
            "risk": {
                "module_method": "Downside shock stress test: 12% simulated shock frequency, with demand and cost impact",
                "loss_probability_pct": round(loss_probability, 2),
                "downside_monthly_profit_p10": money(percentile(profit, 10)),
                "upside_monthly_profit_p90": money(percentile(profit, 90)),
                "top_risk_driver": sensitivity[0]["driver"] if sensitivity else "Not available",
                "risk_band": "High" if loss_probability >= 50 else "Moderate" if loss_probability >= 25 else "Lower"
            }
        },
        "assumptions": {
            "demand_volatility_pct": data.demand_volatility,
            "variable_cost_pct": data.variable_cost_pct,
            "price_uncertainty_pct": 8, "cost_uncertainty_pct": 7
        }
    }
    result["insights"] = build_insights(result, data, module)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO simulations (id,module,idea,created_at,payload) VALUES (:id,:module,:idea,:created,:payload)"),
                     {"id": result["id"], "module": module, "idea": data.idea,
                      "created": result["created_at"], "payload": json.dumps(result)})
    return result

def build_insights(result, data, module):
    m = result["metrics"]
    items = []
    if m["loss_probability"] > 50:
        items.append({"level":"high","title":"Loss probability is elevated",
                      "detail":"More than half of simulated monthly outcomes are loss-making. Revisit pricing, variable costs or customer acquisition spend."})
    elif m["loss_probability"] > 25:
        items.append({"level":"medium","title":"Profitability needs validation",
                      "detail":"A meaningful share of simulated outcomes are loss-making. Test a lower-cost acquisition strategy before scaling."})
    else:
        items.append({"level":"low","title":"Positive operating signal",
                      "detail":"Most simulated monthly outcomes are profitable under the current assumptions. Validate these assumptions with customer research."})
    if m["break_even_customers"] > data.expected_customers:
        items.append({"level":"high","title":"Break-even demand gap",
                      "detail":f"Estimated break-even volume is {m['break_even_customers']:,} customers, above the current expected {data.expected_customers:,}."})
    else:
        items.append({"level":"low","title":"Break-even volume is within target",
                      "detail":"Your expected customer volume is above the modelled break-even threshold."})
    items.append({"level":"info","title":"Run a sensitivity test",
                  "detail":"Change demand volatility, price and costs to see which assumption moves the outcome most."})
    return items

@app.get("/")
def root():
    index = FRONTEND_DIST / "index.html"
    if index.is_file():
        return FileResponse(index)
    return {"name":"VentureMind AI","status":"online","docs":"/docs"}

@app.get("/api/health")
def health(): return {"status":"healthy","simulation_engine":"ready"}

@app.get("/api/dashboard")
def dashboard():
    with engine.begin() as conn:
        total = conn.execute(text("SELECT COUNT(*) FROM simulations")).scalar_one()
        rows = conn.execute(text("SELECT id,module,idea,created_at,payload FROM simulations ORDER BY created_at DESC LIMIT 8")).mappings().all()
    history = []
    for row in rows:
        p = json.loads(row["payload"])
        history.append({"id":row["id"],"module":row["module"],"idea":row["idea"],
                        "created_at":row["created_at"],"profit":p["metrics"]["expected_monthly_profit"],
                        "loss_probability":p["metrics"]["loss_probability"]})
    return {"project":"VentureMind AI","total_simulations":int(total),"history":history,
            "sample_market": load_market_data()}

def load_market_data():
    path = os.path.join(os.path.dirname(__file__), "data", "india_startup_sample.csv")
    df = pd.read_csv(path)
    return df.to_dict(orient="records")

@app.get("/api/market-data")
def market_data():
    rows = load_market_data()
    sectors = {}
    for row in rows:
        sectors.setdefault(row["sector"], []).append(row)
    summary = [{"sector": k, "sample_count": len(v),
                "median_ticket_inr": int(np.median([x["typical_ticket_inr"] for x in v])),
                "median_monthly_customers": int(np.median([x["illustrative_monthly_customers"] for x in v]))}
               for k, v in sectors.items()]
    return {"data": rows, "sector_summary": summary,
            "notice":"Synthetic illustrative dataset created for demonstration. It is not live market research."}

@app.get("/api/simulations/{simulation_id}")
def get_simulation(simulation_id: str):
    with engine.begin() as conn:
        row = conn.execute(text("SELECT payload FROM simulations WHERE id=:id"), {"id": simulation_id}).first()
    if not row:
        raise HTTPException(404, "Simulation not found")
    return json.loads(row[0])

@app.get("/api/simulations/{simulation_id}/csv")
def export_simulation(simulation_id: str):
    from fastapi.responses import StreamingResponse
    with engine.begin() as conn:
        row = conn.execute(text("SELECT payload FROM simulations WHERE id=:id"), {"id": simulation_id}).first()
    if not row:
        raise HTTPException(404, "Simulation not found")
    payload = json.loads(row[0])
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["VentureMind AI simulation", payload["idea"]])
    writer.writerow(["Module", payload["module"]])
    writer.writerow(["Iterations", payload["iterations"]])
    writer.writerow([])
    writer.writerow(["Metric", "Value"])
    for key, value in payload["metrics"].items(): writer.writerow([key, value])
    writer.writerow([])
    writer.writerow(["Scenario", "Annual revenue estimate", "Annual profit estimate", "Monthly customers"])
    for item in payload["scenarios"]: writer.writerow([item["name"], item["revenue"], item["profit"], item["customers"]])
    writer.writerow([])
    writer.writerow(["Month", "Revenue", "Cost", "Profit", "Cash balance"])
    for item in payload.get("monthly_projection", []): writer.writerow([item["month"], item["revenue"], item["cost"], item["profit"], item["cash_balance"]])
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=venturemind-{simulation_id[:8]}.csv"})

@app.post("/api/simulate/{module}")
def simulate(module: str, data: StartupInput):
    if module not in ("market","financial","risk"):
        raise HTTPException(404, "Module must be market, financial or risk")
    return run_simulation(data, module)

@app.get("/api/history")
def history():
    with engine.begin() as conn:
        rows = conn.execute(text("SELECT payload FROM simulations ORDER BY created_at DESC LIMIT 30")).all()
    return {"items":[json.loads(r[0]) for r in rows]}

@app.post("/api/ai-insights")
def ai_insights(body: dict):
    # Gemini is optional. A transparent local fallback keeps the demo functional without a key.
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        try:
            from google import genai
            client = genai.Client(api_key=api_key)
            prompt = ("You are a cautious startup analyst. Explain these Monte Carlo results in plain language. "
                      "Give 3 practical actions and explicitly state uncertainty. Do not guarantee outcomes. "
                      "Keep under 180 words.\n" + json.dumps(body)[:12000])
            response = client.models.generate_content(model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"), contents=prompt)
            return {"provider":"Gemini","text":response.text}
        except Exception as exc:
            return {"provider":"fallback","text":f"AI provider unavailable ({type(exc).__name__}). " + fallback_text(body)}
    return {"provider":"local analysis","text":fallback_text(body)}

def fallback_text(body):
    m = body.get("metrics", {})
    loss = m.get("loss_probability", 0)
    profit = m.get("expected_monthly_profit", 0)
    stance = "prioritise cost reduction and demand validation" if loss > 40 else "validate pricing and acquisition assumptions with a small pilot"
    return (f"The model estimates average monthly profit of ₹{profit:,.0f}, with a {loss:.1f}% chance of a loss-making month. "
            f"Recommended next step: {stance}. Treat these figures as scenario estimates, not guaranteed forecasts. "
            "Test conservative assumptions and collect real customer evidence before committing capital.")

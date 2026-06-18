from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import numpy as np
from sklearn.ensemble import IsolationForest
import requests as _requests
import time
import random
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# =============================================
# PASTE YOUR GEMINI API KEY BETWEEN THE QUOTES
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
# =============================================


ZONES = [
    {
        "zone": "Zone A",
        "ward_name": "Ward 11 - Riverbank Settlement",
        "population": 12000,
        "hours_without_water": 18,
        "has_hospital": True,
        "has_school": True,
        "income_level": "low",
        "supply_percent": 20,
        "flow_history": [100, 98, 97, 99, 95, 20, 18, 22],
        "coordinates": {"lat": 12.9634, "lng": 77.5818},
    },
    {
        "zone": "Zone B",
        "ward_name": "Ward 07 - Central Market",
        "population": 5000,
        "hours_without_water": 2,
        "has_hospital": False,
        "has_school": False,
        "income_level": "high",
        "supply_percent": 70,
        "flow_history": [80, 82, 79, 81, 80, 78, 82, 80],
        "coordinates": {"lat": 12.9895, "lng": 77.6021},
    },
    {
        "zone": "Zone C",
        "ward_name": "Ward 19 - Old Bus Depot",
        "population": 8000,
        "hours_without_water": 10,
        "has_hospital": True,
        "has_school": False,
        "income_level": "low",
        "supply_percent": 35,
        "flow_history": [90, 88, 91, 89, 90, 15, 12, 10],
        "coordinates": {"lat": 12.9488, "lng": 77.6106},
    },
    {
        "zone": "Zone D",
        "ward_name": "Ward 03 - Education Block",
        "population": 3000,
        "hours_without_water": 1,
        "has_hospital": False,
        "has_school": True,
        "income_level": "medium",
        "supply_percent": 85,
        "flow_history": [60, 61, 59, 62, 60, 61, 60, 59],
        "coordinates": {"lat": 12.9987, "lng": 77.5762},
    },
    {
        "zone": "Zone E",
        "ward_name": "Ward 24 - Industrial Edge Slum",
        "population": 15000,
        "hours_without_water": 24,
        "has_hospital": True,
        "has_school": True,
        "income_level": "low",
        "supply_percent": 10,
        "flow_history": [120, 118, 121, 119, 120, 8, 5, 7],
        "coordinates": {"lat": 12.9355, "lng": 77.6451},
    },
]


def detect_anomalies(zones):
    result = []
    for zone in zones:
        history = np.array(zone["flow_history"]).reshape(-1, 1)
        clf = IsolationForest(contamination=0.3, random_state=42)
        clf.fit(history[:5])
        predictions = clf.predict(history)
        is_anomaly = bool(predictions[-1] == -1)
        result.append({**zone, "is_anomaly": is_anomaly, "current_flow": int(zone["flow_history"][-1])})
    return result


def equity_score(zone):
    score = 0
    score += zone["hours_without_water"] * 3
    score += (zone["population"] / 1000) * 2
    if zone["has_hospital"]:
        score += 40
    if zone["has_school"]:
        score += 20
    if zone["income_level"] == "low":
        score += 25
    score += (100 - zone["supply_percent"]) * 0.5
    return round(score, 1)


def redistribution_plan(zones):
    surplus = [z for z in zones if z["supply_percent"] > 60 and z["hours_without_water"] < 3 and not z["is_anomaly"]]
    deficit = [z for z in zones if z["supply_percent"] < 40 or z["hours_without_water"] > 8 or z["is_anomaly"]]
    deficit.sort(key=lambda x: x["score"], reverse=True)

    plan = []
    for s in surplus:
        transferable = s["supply_percent"] - 50
        for d in deficit:
            if transferable <= 0:
                break
            give = min(transferable, 40 - d["supply_percent"])
            if give > 0:
                plan.append({
                    "from": s["zone"],
                    "to": d["zone"],
                    "amount_percent": round(give, 1),
                    "reason": f"{d['zone']} has been dry for {d['hours_without_water']} hours"
                })
                transferable -= give
    return plan


def contamination_risk(hours):
    if hours > 20:
        return "CRITICAL"
    elif hours > 12:
        return "HIGH"
    elif hours > 8:
        return "MODERATE"
    return "NONE"


# ── Gemini helpers ─────────────────────────────────────────────────────────────

_GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "gemini-2.0-flash:generateContent?key={key}"
)


def ask_gemini(prompt: str, retries: int = 3) -> str:
    """Single Gemini call with exponential backoff on 429 / 5xx.
    Called concurrently via ask_gemini_parallel — no artificial delay here.
    """
    url = _GEMINI_URL.format(key=GEMINI_API_KEY)
    body = {"contents": [{"parts": [{"text": prompt}]}]}

    for attempt in range(retries):
        try:
            r = _requests.post(url, json=body, timeout=20)

            if r.status_code == 429:
                retry_after = r.headers.get("Retry-After")
                wait = float(retry_after) if retry_after else (2 ** attempt + random.uniform(1, 2))
                time.sleep(wait)
                continue

            r.raise_for_status()
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]

        except _requests.exceptions.Timeout:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
        except Exception:
            if attempt == retries - 1:
                return _gemini_fallback(prompt)
            time.sleep(2 ** attempt + random.uniform(0, 1))

    return _gemini_fallback(prompt)


def ask_gemini_parallel(prompts: dict) -> dict:
    """Fire all Gemini calls concurrently. prompts = {key: prompt_str}.
    Returns {key: response_str}. Total time ≈ slowest single call, not sum.
    """
    if not prompts:
        return {}
    results = {}
    with ThreadPoolExecutor(max_workers=len(prompts)) as ex:
        futures = {ex.submit(ask_gemini, prompt): key for key, prompt in prompts.items()}
        for future in as_completed(futures):
            key = futures[future]
            try:
                results[key] = future.result()
            except Exception:
                results[key] = _gemini_fallback(prompts[key])
    return results


def _gemini_fallback(prompt: str) -> str:
    """Graceful static fallback when Gemini is unavailable."""
    p = prompt.lower()
    if "sms" in p or "advisory" in p:
        return "⚠️ WATER ADVISORY: Supply disrupted. Boil water before drinking (5 min). Tanker dispatched. — AquaEquity"
    if "restart supply" in p or "field officer" in p:
        return (
            "1. Flush all pipes for 5 minutes before reopening valves.\n"
            "2. Test water samples for bacterial contamination before public use.\n"
            "3. Issue boil-water advisory to residents and notify health officers."
        )
    if "prioritis" in p or "priority" in p:
        return (
            "These zones were prioritised based on population size, hours without water, "
            "presence of hospitals and schools, and low-income status. "
            "Our AI ensures the most vulnerable communities receive water first."
        )
    if "redistribution" in p or "fair" in p:
        return (
            "Water is redistributed from well-supplied zones to critically dry areas. "
            "This mathematically justified approach ensures equitable access for vulnerable communities."
        )
    return "AI explanation temporarily unavailable. Core analysis data above is accurate."


# ── Endpoints ──────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/analyze")
def analyze(language: str = "English"):
    try:
        # 1. Anomaly detection
        zones = detect_anomalies(ZONES)

        # 2. Score each zone
        for z in zones:
            z["score"] = equity_score(z)

        # 3. Sort by priority
        zones.sort(key=lambda x: x["score"], reverse=True)

        # 4. Redistribution
        plan = redistribution_plan(zones)

        # 5. Mark contamination / advisory / tanker flags (no Gemini yet)
        advisory_zones = []
        tanker_zones = []
        for z in zones:
            risk = contamination_risk(z["hours_without_water"])
            z["contamination_risk"] = risk
            z["advisory_triggered"] = z["is_anomaly"] and z["hours_without_water"] > 8
            z["needs_tanker"] = z["hours_without_water"] > 12 and z["income_level"] == "low" and z["is_anomaly"]
            if z["advisory_triggered"]:
                advisory_zones.append(z["zone"])
            if z["needs_tanker"]:
                tanker_zones.append(z["zone"])

        # 6. Build ALL Gemini prompts and fire them in parallel ─────────────────
        prompts = {}

        # Contamination instructions for HIGH/CRITICAL zones
        for z in zones:
            if z["contamination_risk"] in ["HIGH", "CRITICAL"]:
                prompts[f"contamination_{z['zone']}"] = (
                    f"{z['zone']} has been without water for {z['hours_without_water']} hours. "
                    f"Pipes lost pressure. Sewage backflow risk is real. "
                    f"Give exactly 3 numbered steps for a field officer to safely restart supply. "
                    f"Be specific and simple. Respond entirely in {language}."
                )

        # SMS advisories for triggered zones
        for z in zones:
            if z["advisory_triggered"]:
                prompts[f"sms_{z['zone']}"] = (
                    f"Write a water safety SMS for residents of {z['zone']} in India. "
                    f"No water for {z['hours_without_water']} hours. "
                    f"Mention FSSAI guideline: boil water 5 minutes. Free tanker dispatched. "
                    f"Under 160 characters. Start with warning emoji. Respond entirely in {language}."
                )

        # Distribution explanation
        top3 = "\n".join([
            f"{z['zone']}: score {z['score']}, {z['hours_without_water']}hrs dry, "
            f"pop {z['population']}, hospital={z['has_hospital']}, income={z['income_level']}"
            for z in zones[:3]
        ])
        prompts["distribution_explanation"] = (
            f"Top 3 priority water zones in an Indian city:\n{top3}\n"
            f"In 3 empathetic lines explain why these zones were prioritised. "
            f"Mention vulnerable people. Sound like a caring municipal AI. Respond entirely in {language}."
        )

        # Redistribution explanation
        plan_text = "\n".join([
            f"{p['from']} gives {p['amount_percent']}% to {p['to']}: {p['reason']}"
            for p in plan
        ])
        prompts["redistribution_explanation"] = (
            f"Water redistribution plan for an Indian city:\n{plan_text}\n"
            f"In 3 empathetic lines explain why this is fair and mathematically justified. "
            f"Mention vulnerable zones that benefit. Sound like a caring municipal AI. Respond entirely in {language}."
        )

        # Fire ALL prompts concurrently
        gemini_results = ask_gemini_parallel(prompts)

        # 7. Unpack results back into zones / top-level fields
        contamination_instructions = {}
        for z in zones:
            key = f"contamination_{z['zone']}"
            if key in gemini_results:
                contamination_instructions[z["zone"]] = gemini_results[key]

            sms_key = f"sms_{z['zone']}"
            z["sms_advisory"] = gemini_results.get(sms_key, "")

        distribution_explanation = gemini_results.get("distribution_explanation", _gemini_fallback("priority"))
        redistribution_explanation = gemini_results.get("redistribution_explanation", _gemini_fallback("redistribution"))

        return {
            "zones": zones,
            "redistribution_plan": plan,
            "redistribution_explanation": redistribution_explanation,
            "distribution_explanation": distribution_explanation,
            "contamination_instructions": contamination_instructions,
            "tanker_zones": tanker_zones,
            "advisory_zones": advisory_zones,
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        from fastapi import HTTPException
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/analyze/demo")
def analyze_demo(language: str = "English"):
    """Returns instant demo data — no ML, no Gemini. Used as fallback."""
    zones = [
        {"zone":"Zone E","ward_name":"Ward 24 - Industrial Edge Slum","population":15000,"hours_without_water":24,"has_hospital":True,"has_school":True,"income_level":"low","supply_percent":10,"is_anomaly":True,"needs_tanker":True,"contamination_risk":"CRITICAL","advisory_triggered":True,"score":185,"current_flow":7,"coordinates":{"lat":12.9355,"lng":77.6451},"sms_advisory":"⚠️ WATER ADVISORY [Zone E]: No supply for 24 hrs. BOIL water before drinking. Free tanker dispatched. — AquaEquity / BBMP"},
        {"zone":"Zone A","ward_name":"Ward 11 - Riverbank Settlement","population":12000,"hours_without_water":18,"has_hospital":True,"has_school":True,"income_level":"low","supply_percent":20,"is_anomaly":True,"needs_tanker":True,"contamination_risk":"HIGH","advisory_triggered":True,"score":165,"current_flow":22,"coordinates":{"lat":12.9634,"lng":77.5818},"sms_advisory":"⚠️ WATER ADVISORY [Zone A]: No supply for 18 hrs. Boil water. Pipeline restoration underway. — AquaEquity"},
        {"zone":"Zone C","ward_name":"Ward 19 - Old Bus Depot","population":8000,"hours_without_water":10,"has_hospital":True,"has_school":False,"income_level":"low","supply_percent":35,"is_anomaly":True,"needs_tanker":False,"contamination_risk":"MODERATE","advisory_triggered":True,"score":112,"current_flow":10,"coordinates":{"lat":12.9488,"lng":77.6106},"sms_advisory":"⚠️ WATER ADVISORY [Zone C]: Low supply. Boil water before use. — AquaEquity"},
        {"zone":"Zone B","ward_name":"Ward 07 - Central Market","population":5000,"hours_without_water":2,"has_hospital":False,"has_school":False,"income_level":"high","supply_percent":70,"is_anomaly":False,"needs_tanker":False,"contamination_risk":"LOW","advisory_triggered":False,"score":32,"current_flow":80,"coordinates":{"lat":12.9895,"lng":77.6021},"sms_advisory":""},
        {"zone":"Zone D","ward_name":"Ward 03 - Education Block","population":3000,"hours_without_water":1,"has_hospital":False,"has_school":True,"income_level":"medium","supply_percent":85,"is_anomaly":False,"needs_tanker":False,"contamination_risk":"LOW","advisory_triggered":False,"score":28,"current_flow":61,"coordinates":{"lat":12.9987,"lng":77.5762},"sms_advisory":""},
    ]
    return {
        "zones": zones,
        "redistribution_plan": [
            {"from":"Zone B","to":"Zone E","amount_percent":10.0,"reason":"Zone E has been dry for 24 hours"},
            {"from":"Zone D","to":"Zone A","amount_percent":15.0,"reason":"Zone A has been dry for 18 hours"},
        ],
        "redistribution_explanation": "Water is being redirected from well-supplied zones to critically dry areas. Zone E and Zone A, serving vulnerable low-income communities with hospitals and schools, are prioritised. This redistribution ensures equitable access for those who need it most.",
        "distribution_explanation": "Zone E, Zone A, and Zone C have been prioritised as they serve the largest vulnerable populations — low-income households, hospitals, and schools — with the longest supply disruptions. Our AI ensures the most at-risk communities receive water first.",
        "contamination_instructions": {
            "Zone E": "1. Flush all pipes for 5 minutes before reopening valves.\n2. Test water samples for bacterial contamination before public use.\n3. Issue boil-water advisory to residents via SMS and public announcement.",
            "Zone A": "1. Check for sewage backflow near Zone A main junction.\n2. Chlorinate supply at source before reopening.\n3. Notify health officers and post advisories at community taps."
        },
        "tanker_zones": ["Zone E","Zone A"],
        "advisory_zones": ["Zone E","Zone A","Zone C"],
    }

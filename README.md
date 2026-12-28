# TurnBoard — Rental Cleaning Turnover Scheduler Powered by Claude MCP

**Zero AI inside. Zero AI API keys. Built for the Volopay Product & Tech Assignment.**

TurnBoard is a lightweight ops platform for **Airbnb / short-term rental hosts and boutique property managers (2–10 listings)**.
- Hosts paste messy guest checkout messages (WhatsApp, Airbnb, early checkout notices, pet/crib requests) into **Claude**.
- Claude calls TurnBoard's MCP server (`create_turnover`) to build a structured, room-by-room cleaning turnover job.
- The **host edits** tasks, door lock code, priority, or assigned cleaner in TurnBoard (`/`).
- The **cleaner opens a no-login mobile checklist link** (`/t/<token>`), taps off tasks in real time, flags maintenance issues, and marks the unit **Ready for Guest**.

---

## Why TurnBoard is Completely Unique
- **Zero overlap with Volopay:** Not corporate cards, AP, invoicing, quoting, or procurement.
- **Not a website builder or online shop.**
- **Proven willingness to pay:** Existing tools charge real money — Turno charges **$10/property/month** and Breezeway charges **$19.99/unit/month**.
- **Zero AI inside:** Only `fastapi`, `uvicorn`, `pydantic`, and Python stdlib `sqlite3`.

---

## Run Locally (30 seconds)
```bash
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
- **Host Dashboard:** http://localhost:8000
- **MCP Endpoint:** http://localhost:8000/mcp
- **Health Check:** http://localhost:8000/health

---

## Deploy Live in 2 Minutes (Free on Render)
1. Push `turnboard/` to a GitHub repository.
2. Go to [render.com](https://render.com) → **New** → **Web Service** → select your repo.
3. Build Command: `pip install -r requirements.txt`
4. Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Click **Deploy** and copy your live URL (e.g. `https://turnboard-mcp.onrender.com`).

---

## Connect Claude to TurnBoard (MCP)
### Option A: Claude.ai (Web / Mobile)
1. **Settings → Connectors → Add custom connector**
2. Paste `https://<your-app-url>/mcp`

### Option B: Claude Desktop (`claude_desktop_config.json`)
```json
{
  "mcpServers": {
    "turnboard": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "https://<your-app-url>/mcp"]
    }
  }
}
```

### Demo Prompt to Paste in Claude
> "Create a turnover in TurnBoard for Beach Loft #3 in Goa. Guest checked out early at 10am and had a golden retriever, so deep-vacuum the sofa. Next VIP guests arrive at 3pm and need extra coffee pods and 4 fresh bath towels. Mark it urgent, access code 3041#, assign cleaner Anita."

---

## What to Submit to Volopay
1. **Video link** (≤ 5 minutes — use `PITCH_SCRIPT.md`).
2. **Live app link** (`https://<your-app-url>/` — no login needed).
3. **MCP link** (`https://<your-app-url>/mcp` + setup steps above).

# TurnBoard — 5-Minute Video Pitch Script (Volopay Assignment)

**Target runtime:** 4 min 45 sec (strict 5:00 max — never go over!).

---

## 1. Who you are (0:00 – 0:45 | 45 sec)
> "Hey Volopay team — I'm **[Your Name]**, founder of **TurnBoard**, based in **[City]**.
> My background is in **[your role/major/experience]**. I like building small, practical software that replaces messy WhatsApp coordination in real-world operations — without inflating costs by wrapping LLM APIs inside the app."

---

## 2. Your best work (0:45 – 1:15 | 30 sec)
> "The project I'm proudest of is **[Project Name]**.
> **[One concrete metric/proof]** — e.g., shipped in **[X weeks]**, adopted by **[X users]**, or cut **[task]** from **[X hours]** to **[Y minutes]**.
> It proved to me that one focused workflow that works reliably beats ten half-built features."

---

## 3. Why this business will win (1:15 – 2:15 | 1 min)
> "This is **TurnBoard** — a cleaning turnover scheduler for **Airbnb hosts and boutique rental managers with 2 to 10 properties**.
>
> **The problem:** Every checkout brings messy guest messages — early checkouts, pets, broken latches, extra cribs. Today hosts forward screenshots on WhatsApp and hope nothing gets missed. Existing tools charge real money: **Turno costs $10/property/month** and **Breezeway costs $19.99/unit/month**.
>
> **Why people need TurnBoard (and not just Claude):** Claude can read messy guest messages and structure the cleaning checklist — *but Claude can't stay live after the chat ends*. It can't give your cleaner a no-login mobile link, save checked-off tasks in real time, capture maintenance issue alerts, or show the host a live 'Ready for Guest' board.
>
> **Zero AI inside:** Customers use their own Claude plan over MCP. TurnBoard pays **₹0 for AI**."

---

## 4. Live Demo (2:15 – 4:15 | 2 min)
Split screen: **Claude** on the left, **TurnBoard** on the right.

1. **(0:25) Ask Claude:** Paste:
   > *"Create a turnover in TurnBoard for Beach Loft #3 in Goa. Guest checked out early at 10am and had a golden retriever, so deep-vacuum the sofa. Next VIP guests arrive at 3pm and need extra coffee pods and 4 fresh bath towels. Mark it urgent, access code 3041#, assign cleaner Anita."*
   Show Claude calling `create_turnover` via MCP and returning the live host link and cleaner link.

2. **(0:30) Appears in TurnBoard:** Hit Refresh on the Host Dashboard. Show `Beach Loft #3` with the **`Claude MCP`** badge, **`Urgent`** tag, door code, and room-by-room tasks.

3. **(0:30) Human edits it:** Add a task (*"Bedroom — Replace king linens & spray linen mist"*), update cleaner to `Anita M.`, click **Save Changes**.

4. **(0:35) Cleaner live workflow:** Open the mobile **Cleaner Checklist Link** (`/t/<token>`). Check off 2 tasks (progress bar jumps live to **50%**), flag an issue (*"Balcony latch loose"*), hit **Mark Unit Ready for Guest** → refresh Host Dashboard to show **Ready for Guest** + the flagged issue alert!

---

## 5. The Money (4:15 – 5:00 | 45 sec)
> "With **zero AI API costs**, the unit economics are super clean:
> - **Cost per customer:** **~$0.05–$0.10/month** (one $7/month server + SQLite easily handles 100+ hosts).
> - **Pricing:** **$19/month flat** for up to 10 properties (or ₹999/mo in India) — **under half the cost of Turno at 5+ listings** and **99% gross margin**.
> - **First 100 customers:** Direct outreach in Airbnb host communities (r/Airbnb_hosts, Facebook host groups, Goa/Bengaluru homestay hosts), plus listing as a free connector in MCP directories with a 14-day free trial.
> - **Year 1:** 250 paying hosts × $19/mo = **$4,750 MRR (~$57K ARR)**, profitable from customer #1.
> - **Year 3:** 4,000 paying hosts & boutique property managers (adding WhatsApp reminders + photo proof) = **$76K MRR (~$912K ARR)**.
>
> Live app and MCP links are in the submission below — thanks!"

---

### Numbers Cheat Sheet
| Metric | Value |
| --- | --- |
| AI API cost per customer | $0 / ₹0 |
| Hosting cost per customer | ~$0.05–$0.10/mo |
| TurnBoard price | $19/mo flat (up to 10 units) / ₹999/mo |
| Competitors | Turno ($10/unit/mo) · Breezeway ($19.99/unit/mo) |
| Gross margin | ~99% |
| Year 1 | 250 hosts → $4.75K MRR (~$57K ARR) |
| Year 3 | 4,000 hosts → $76K MRR (~$912K ARR) |

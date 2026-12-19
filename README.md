<!--
  GITHUB PROFILE: Sowmya Damodaran J (SowmyadamodaranJ)
  Design System: White + Ice Blue + Cyber Jade + Dark Slate (Subtle Liquid Glass)
  Structured Sources: data/projects.json · data/decisions.json · data/experiments.json · data/daily-progress.json
-->

<p align="center">
  <img src="assets/hero-liquid-glass.svg" width="100%" alt="Sowmya Damodaran J — AI Engineering, Full-Stack Development, and Creative Design"/>
</p>

## 1. Hero

<table>
<tr>
<td width="30%" align="center" valign="middle">
  <img src="assets/profile-photo.png" width="215" alt="Sowmya Damodaran J portrait"/>
</td>
<td width="70%" valign="middle">

### Sowmya Damodaran J
**AI Engineer / Agentic AI Engineer Direction · Full-Stack Developer**

Third-year undergraduate building intelligent systems, practical ML pipelines, and full-stack applications while exploring visual design.

> *"My goal is big, but my determination is bigger."*

<p>
  ⌘ <a href="https://github.com/SowmyadamodaranJ">GitHub</a> &nbsp;·&nbsp;
  ◈ <a href="https://linkedin.com/in/sowmya-damodaran-j-69232732a">LinkedIn</a> &nbsp;·&nbsp;
  ⟨/⟩ <a href="https://leetcode.com/u/Sowmya_damodaran/">LeetCode</a> &nbsp;·&nbsp;
  ✦ <a href="https://www.codechef.com/users/damodaran_2007">CodeChef</a> &nbsp;·&nbsp;
  ✉ <a href="mailto:jsdamu2007@gmail.com">Email</a>
</p>

</td>
</tr>
</table>

---

## 2. About

I am pursuing a **B.Tech in Information Technology** (`2024–2028`) at **Chennai Institute of Technology**.

My technical focus centers on applied **AI engineering**, **machine learning evaluation**, and **end-to-end software development**—turning ideas into maintainable systems backed by clear data flows and measurable experiments.

I approach engineering through steady problem-solving, continuous learning, and hands-on prototyping across backend services, web interfaces, and visual communication.

---

## 3. Technical Toolkit

> **Proficiency note:** Core problem-solving and project work rely on `Python`, `Java`, `React`, and applied ML tools; `SQL (basic)` and specialized cloud/security tools are used in scoped projects and lab environments.

**Languages**

<p>
  <img src="assets/tech/python.svg" height="32" alt="Python"/>
  <img src="assets/tech/java.svg" height="32" alt="Java"/>
  <img src="assets/tech/sql-basic.svg" height="32" alt="SQL (basic)"/>
</p>

**Frontend**

<p>
  <img src="assets/tech/react.svg" height="32" alt="React"/>
  <img src="assets/tech/nextjs.svg" height="32" alt="Next.js"/>
  <img src="assets/tech/flutter.svg" height="32" alt="Flutter"/>
  <img src="assets/tech/tailwindcss.svg" height="32" alt="Tailwind CSS"/>
</p>

**Backend**

<p>
  <img src="assets/tech/fastapi.svg" height="32" alt="FastAPI"/>
  <img src="assets/tech/firebase.svg" height="32" alt="Firebase"/>
</p>

**AI / ML**

<p>
  <img src="assets/tech/gemini-api.svg" height="32" alt="Gemini API"/>
  <img src="assets/tech/llm-integration.svg" height="32" alt="LLM integration"/>
  <img src="assets/tech/xgboost.svg" height="32" alt="XGBoost"/>
  <img src="assets/tech/shap.svg" height="32" alt="SHAP"/>
  <img src="assets/tech/mlflow.svg" height="32" alt="MLflow"/>
</p>

**Cloud / Engineering**

<p>
  <img src="assets/tech/aws.svg" height="32" alt="AWS"/>
  <img src="assets/tech/cloud-run.svg" height="32" alt="Google Cloud Run"/>
  <img src="assets/tech/git.svg" height="32" alt="Git"/>
</p>

**Cybersecurity**

<p>
  <img src="assets/tech/nmap.svg" height="32" alt="Nmap"/>
  <img src="assets/tech/burp-suite.svg" height="32" alt="Burp Suite"/>
  <img src="assets/tech/openvas.svg" height="32" alt="OpenVAS"/>
</p>

---

## 4. Featured Projects

> Source of truth: [data/projects.json](data/projects.json). All three featured engineering projects are grounded in verified source repositories or clearly marked prototype scope.

<table>
<tr>
<td width="33%" valign="top">

### Smart Factory Predictive Maintenance
**Status:** `Engineering Prototype (PBL)`

- **Problem:** Predicting industrial equipment component failures ahead of breakdown from hourly telemetry, error logs, and maintenance histories.
- **Approach:** End-to-end ML & MLOps pipeline with single-pass authentic data loading, 31 lag/rolling features, chronological splitting, `XGBoost v2.0.0`, `TreeSHAP` explanations, `MLflow` tracking, and `DVC` stages.
- **Verified Stack:** `Python` · `XGBoost` · `SHAP` · `MLflow` · `Flask` (backend) · `React Vite` (primary UI) · `Streamlit` (secondary UI) · `Docker`
- **Evidence:** [Repository](https://github.com/SowmyadamodaranJ/MLOPS) · [Phase 6 Audit Report](https://github.com/SowmyadamodaranJ/MLOPS/blob/main/PHASE_6_FINAL_AUDIT_REPORT.md)

</td>
<td width="33%" valign="top">

### Mentora AI Interview Coach
**Status:** `Live Web Application`

- **Problem:** Providing structured mock interview practice with actionable feedback and progress analytics.
- **Approach:** Full-stack SPA supporting mock interview flows, speech-recognition and facial-expression analysis concepts, confidence/performance analytics (`Recharts`), history, and authentication (`Supabase`).
- **Verified Stack:** `React` · `TypeScript` · `Tailwind CSS` · `Supabase` · `Recharts` · `Vite`
- **Evidence:** [Live App](https://mentora-by-damo.vercel.app/) · [Repository](https://github.com/SowmyadamodaranJ/Mentora)

</td>
<td width="33%" valign="top">

### HarvestOps
**Status:** `Private / Prototype`

- **Problem:** Helping farmers evaluate post-harvest choices between immediate selling and storage across local mandi markets.
- **Approach:** AgTech decision-support prototype focused on `SELL / STORE / mandi` comparison workflows and farmer-oriented information views; automated SMS/WhatsApp flows remain planned.
- **Stack:** `React` · `FastAPI` · `PWA`
- **Evidence:** Public repository not yet published.

</td>
</tr>
</table>

---

## 5. Architecture Lab

Verified component boundaries and data flows from public source repositories.

<p align="center">
  <img src="assets/architecture/mlops-pipeline.svg" width="100%" alt="Smart Factory Predictive Maintenance System Architecture"/>
</p>

- **Smart Factory stack clarification (source-verified):** In `SowmyadamodaranJ/MLOPS`, the primary backend API is **Flask** (`backend/app.py`), the primary UI is **React Vite** (`frontend/`), and **Streamlit** (`src/dashboard/app.py`) is a secondary diagnostic dashboard—decoupled from training artifacts via `models/saved_models/feature_names.pkl`. See [docker-compose.yml](https://github.com/SowmyadamodaranJ/MLOPS/blob/main/docker-compose.yml).

<p align="center">
  <img src="assets/architecture/mentora-system.svg" width="100%" alt="Mentora AI Interview Coach Component Architecture"/>
</p>

- **Mentora boundaries:** Browser SPA modules (`src/pages/*`) share session state via `src/contexts/` and `src/hooks/`, persisting data through `@supabase/supabase-js` and `supabase/` schema definitions. See [Mentora src/pages](https://github.com/SowmyadamodaranJ/Mentora/tree/main/src/pages).
- **HarvestOps:** Architecture diagram omitted until a public repository is published so planned features are never depicted as implemented code.

---

## 6. Engineering Decisions

> Source of truth: [data/decisions.json](data/decisions.json).

| Decision | Problem & Alternatives | Selected Approach, Reason & Limitations |
| :--- | :--- | :--- |
| **ADR-001:** Chronological Split + `0.8781` Threshold (`MLOPS`) | 365-day-shifted synthetic telemetry leaked across random splits.<br/>*Alternatives:* Random split; default `0.50` cutoff. | Enforced single-pass loading (`876,100` rows) + chronological split + F1-maximized threshold (`0.8781`). **Reason:** Authentic temporal evaluation over inflated `99.9%` metrics. **Limit:** Single temporal split. |
| **ADR-002:** KS Drift Fallback Over Evidently AI (`MLOPS`) | Evidently AI failed on Python 3.13 (Pydantic v1 internals).<br/>*Alternatives:* Downgrade Python globally; disable drift checks. | Implemented statistical Kolmogorov-Smirnov (KS) fallback in `drift_service.py`. **Reason:** Preserves runtime stability on Python 3.13. **Limit:** Univariate tests only. |
| **ADR-003:** Direct PNG Portrait & Pure SVG Telemetry (`Profile`) | Raw GitHub SVG CSP (`default-src 'none'`) blocks embedded `data:` URIs in `<img>`, and external graph proxies returned HTTP `402`.<br/>*Alternatives:* Base64 SVG portrait; third-party proxies. | Render `assets/profile-photo.png` directly and generate SVGs in Python via GitHub Actions. **Reason:** Reliable rendering and automated refresh. **Limit:** Synced per schedule/push. |
| **ADR-004:** Latest-Valid-Wins & Stale-Calendar Guard (`Profile`) | First-entry-wins dropped updated check-ins; clamping `today` masked stale calendars.<br/>*Alternatives:* First-entry-wins; showing `0` on API errors. | Schema validation, latest-valid-entry-wins per date, and stale-calendar flag (`stale_gap > 1 day`). **Reason:** Honest reporting without data loss. **Limit:** Skips malformed rows instead of auto-repairing. |

---

## 7. Research & Experiment Log

> Source of truth: [data/experiments.json](data/experiments.json) · Evidence: [MLOPS Phase 6 Final Audit Report](https://github.com/SowmyadamodaranJ/MLOPS/blob/main/PHASE_6_FINAL_AUDIT_REPORT.md).

<p align="center">
  <img src="assets/research/mlops-experiment-comparison.svg" width="100%" alt="MLOPS Phase 6 Experiment Evaluation Chart"/>
</p>

| Experiment | Objective & Approach | Observed Result | Limitation / Next Improvement |
| :--- | :--- | :--- | :--- |
| **EXP-001**<br/>Chronological Split & Leakage Fix | Remove 365-day-shifted synthetic leakage across Azure PdM (`876,100` rows, `31` features); retrain LR, DT, RF, `XGBoost v2.0.0` in `MLflow`. | `XGBoost` champion: F1 `0.8250`, ROC-AUC `0.8870`, Acc `0.8420`, Prec `0.8160`, Rec `0.8350`. | Per-model LR/DT/RF table omitted in audit report; export side-by-side MLflow metrics next. |
| **EXP-002**<br/>Threshold Sweep & Fleet Triage | Tune F1 threshold across `100` machines and replace static `age > 18` rules with Decision Engine tiers (`MONITOR`/`WARNING`/`CRITICAL`). | Threshold `0.8781` produced `51` Healthy / `38` Warning / `11` Critical (`<15ms`, `56/56` tests passed). | Maintenance cost asymmetry not modeled; test cost-weighted threshold sensitivity. |
| **EXP-003**<br/>TreeSHAP & KS Drift Fallback | Validate `/api/explain` attributions on Machines `1`, `35`, `94` and maintain Python 3.13 drift checks via KS fallback. | `volt_rolling24h_mean` (`-0.856` M1 / `+2.631` M35) & `total_errors_rolling24h` (`+6.223` M94); `52` backend tests passed (`69%–88%` cov). | KS is univariate; Docker container unrun locally. Add containerized multivariate checks. |

---

## 8. Coding & Problem Solving

Consolidated statistics from **LeetCode** and **CodeChef** (timestamped inside the card; refreshed automatically via [generate_daily_momentum.py](scripts/generate_daily_momentum.py)).

<p align="center">
  <img src="assets/coding-profiles.svg" width="100%" alt="Coding and Problem Solving — LeetCode and CodeChef"/>
</p>

- **Verified Profiles:** [LeetCode (`Sowmya_damodaran`)](https://leetcode.com/u/Sowmya_damodaran/) · [CodeChef (`damodaran_2007`)](https://www.codechef.com/users/damodaran_2007)

---

## 9. GitHub Activity

> Note: Public GitHub contributions reflect public repository activity only and are not a complete measure of total coding work or private projects.

<p align="center">
  <img src="assets/streak-pulse.svg" width="100%" alt="Streak Pulse — Verified GitHub Contribution Streak and Heatmap"/>
</p>

<p align="center">
  <img src="assets/contribution-arcade.svg" width="100%" alt="Contribution Arcade — Daily Game Animation of Verified GitHub Contributions"/>
</p>

<p align="center">
  <img src="assets/daily-momentum.svg" width="100%" alt="Daily Momentum — Recent Public Activity and Self-Reported Check-In"/>
</p>

<p align="center">
  <sub>Automated daily at ~8:30 PM IST via <a href=".github/workflows/daily-momentum.yml">GitHub Actions</a> · <a href="data/weekly-review.md">Weekly Review</a> · <a href="data/daily-progress.json">Daily Check-In Log</a></sub>
</p>

---

## 10. Creative Index

### Beyond Engineering. Into Creativity.

A collection of visual ideas, design explorations and creative inspiration.

<p align="center">
  <a href="https://in.pinterest.com/jsdamu618/">
    <img src="assets/creative/pinterest-index.svg" width="100%" alt="Pinterest Creative Index — @jsdamu618"/>
  </a>
</p>

- **Pinterest Profile:** [in.pinterest.com/jsdamu618](https://in.pinterest.com/jsdamu618/) (`@jsdamu618`)
- **Transparency Note:** Pinterest is a curated inspiration platform and individual boards/pins are client-rendered (not scraped automatically). Original design files are distinguished from curated inspiration and will be added under `assets/creative/` when published.

---

## 11. Certifications & Learning

> Prior topic records preserved below; issuing organisations, credential IDs, and verification links are not currently stored in this repository and are omitted rather than invented.

| Certification Topic | Verification Status |
| :--- | :--- |
| **Introduction to Modern AI** | Issuer / credential URL not yet added |
| **AWS Cloud Essentials** | Issuer / credential URL not yet added |
| **Introduction to Data Science** | Issuer / credential URL not yet added |
| **Introduction to Cyber Security** | Issuer / credential URL not yet added |
| **Introduction to IoT** | Issuer / credential URL not yet added |

---

## 12. Connect

<p align="center">
  ⌘ <a href="https://github.com/SowmyadamodaranJ">GitHub</a> &nbsp;·&nbsp;
  ◈ <a href="https://linkedin.com/in/sowmya-damodaran-j-69232732a">LinkedIn</a> &nbsp;·&nbsp;
  ✉ <a href="mailto:jsdamu2007@gmail.com">Email</a> &nbsp;·&nbsp;
  ⟨/⟩ <a href="https://leetcode.com/u/Sowmya_damodaran/">LeetCode</a> &nbsp;·&nbsp;
  ✦ <a href="https://www.codechef.com/users/damodaran_2007">CodeChef</a> &nbsp;·&nbsp;
  ❖ <a href="https://in.pinterest.com/jsdamu618/">Pinterest</a>
</p>

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:E0F2FE,50:F0F7FF,100:CCFBF1&height=80&section=footer&text=Sowmya%20Damodaran%20J&fontColor=0F172A&fontSize=15" width="100%" alt="Sowmya Damodaran J footer"/>
</p>

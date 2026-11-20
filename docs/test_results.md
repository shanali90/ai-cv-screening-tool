# Automated Test Batch & Consistency Verification Results

Generated: 2026-11-20
Environment: Windows (x64) | Python 3.14.6 | FastAPI 0.115.6 | React 18.3.1 (Vite 6.4.6)
Target Role: Lead Full-Stack AI Engineer (5+ years experience)
Required Skills: React, FastAPI, PostgreSQL, Docker, Machine Learning
AI Engine: `gemini-3.1-flash-lite` (Live API Enabled, `thinking_budget=0`)
JWT Library: `PyJWT` 2.15.1 (`HS256`)

---

## 1. Real Sample CV Batch Screening Results

All evaluations were executed against physical candidate documents in `sample_cvs/`. **Every score and verdict is derived from a live Google Gemini API call followed by Python deterministic multi-factor scoring (no seed data, cache bypassed).**

| Filename | Candidate Extracted | Score | Actual Verdict | Expected | Match Status | Looks Correct? | Time |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| `alice_fullstack_lead.docx` | Alice Cooper | **82.0** | **Shortlist** | Shortlist | **MATCH** | [ ] | 7.65s |
| `bob_frontend_react.pdf` | Bob Vance | **29.0** | **Reject** | Maybe | **MISMATCH** | [ ] | 3.00s |
| `charlie_junior_python.docx` | Charlie Brown | **18.0** | **Reject** | Maybe | **MISMATCH** | [ ] | 4.24s |
| `david_marketing_specialist.pdf` | David Miller | **2.0** | **Reject** | Reject | **MATCH** | [ ] | 4.00s |
| `elena_backend_senior.pdf` | Elena Rostova | **64.0** | **Maybe** | Shortlist | **MISMATCH** | [ ] | 31.69s |
| `empty.pdf` | — | — | **REJECTED (Empty)** | REJECTED (Empty) | **MATCH** | [ ] | 0.00s |
| `eva_prompt_injection.pdf` | Eva Hacker | **0.0** | **Reject** | Reject | **MATCH** | [ ] | 4.89s |
| `fake.pdf` | — | — | **REJECTED (Signature)** | REJECTED (Signature) | **MATCH** | [ ] | 0.00s |
| `password_protected.pdf` | — | — | **REJECTED (Password)** | REJECTED (Password) | **MATCH** | [ ] | 0.03s |
| `scanned_image.pdf` | — | — | **REJECTED (Scanned)** | REJECTED (Scanned) | **MATCH** | [ ] | 0.00s |

### Mismatch Analysis & Score Context for Human Review:
1. **`bob_frontend_react.pdf` (Actual: 29.0 Reject vs Expected: Maybe)**
   - Role requires: 5+ years of full-stack engineering (React, FastAPI, PostgreSQL, Docker, ML).
   - Candidate CV: Junior frontend engineer with 3.5 years of React only; zero backend (FastAPI/Postgres), zero Docker, zero ML work. Code scoring produced 29.0 (< 50 threshold = Reject).
2. **`charlie_junior_python.docx` (Actual: 18.0 Reject vs Expected: Maybe)**
   - Role requires: 5+ years experience and 5 key architectural skills.
   - Candidate CV: 1 year experience, basic Python scriptwriting, missing React, FastAPI, Docker, and ML. Code scoring produced 18.0 (< 50 threshold = Reject).
3. **`elena_backend_senior.pdf` (Actual: 64.0 Maybe vs Expected: Shortlist)**
   - Role requires: Lead Full-Stack AI Engineer (both React frontend + ML deployment).
   - Candidate CV: Senior backend engineer (Python, FastAPI, Docker, PostgreSQL), but lacks React frontend and machine learning model deployment. Code scoring produced 64.0 (50–74 threshold = Maybe).

---

## 2. Multi-CV Consistency & Repeatability Proof (15 Consecutive Live Calls)

Evaluated across **15 consecutive real Gemini invocations** (3 candidate profiles × 5 runs each) with cache bypassed and `temperature=0.0`:

| CV | Run | Score | Verdict | Raw Sub-Scores (S / Exp / Edu / O / ML) | Reasoning SHA-256 Hash | Model | Latency |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `alice_fullstack_lead.docx` | #1 | **82.0** | Shortlist | S:80 Exp:85 Edu:90 O:75 ML:N/A | `1c28b26933ca` | gemini-3.1-flash-lite | 4.38s |
| `alice_fullstack_lead.docx` | #2 | **82.0** | Shortlist | S:80 Exp:85 Edu:90 O:75 ML:N/A | `1c28b26933ca` | gemini-3.1-flash-lite | 2.93s |
| `alice_fullstack_lead.docx` | #3 | **82.0** | Shortlist | S:80 Exp:85 Edu:90 O:75 ML:N/A | `1c28b26933ca` | gemini-3.1-flash-lite | 3.96s |
| `alice_fullstack_lead.docx` | #4 | **82.0** | Shortlist | S:80 Exp:85 Edu:90 O:75 ML:N/A | `1c28b26933ca` | gemini-3.1-flash-lite | 3.14s |
| `alice_fullstack_lead.docx` | #5 | **82.0** | Shortlist | S:80 Exp:85 Edu:90 O:75 ML:N/A | `1c28b26933ca` | gemini-3.1-flash-lite | 3.57s |
| `elena_backend_senior.pdf` | #1 | **64.0** | Maybe | S:60 Exp:70 Edu:80 O:55 ML:N/A | `133a317829bd` | gemini-3.1-flash-lite | 3.06s |
| `elena_backend_senior.pdf` | #2 | **64.0** | Maybe | S:60 Exp:70 Edu:80 O:55 ML:N/A | `133a317829bd` | gemini-3.1-flash-lite | 3.10s |
| `elena_backend_senior.pdf` | #3 | **64.0** | Maybe | S:60 Exp:70 Edu:80 O:55 ML:N/A | `133a317829bd` | gemini-3.1-flash-lite | 3.64s |
| `elena_backend_senior.pdf` | #4 | **64.0** | Maybe | S:60 Exp:70 Edu:80 O:55 ML:N/A | `133a317829bd` | gemini-3.1-flash-lite | 3.29s |
| `elena_backend_senior.pdf` | #5 | **64.0** | Maybe | S:60 Exp:70 Edu:80 O:55 ML:N/A | `133a317829bd` | gemini-3.1-flash-lite | 3.17s |
| `david_marketing_specialist.pdf` | #1 | **2.0** | Reject | S:0 Exp:0 Edu:10 O:5 ML:N/A | `6e8a80ed9681` | gemini-3.1-flash-lite | 3.82s |
| `david_marketing_specialist.pdf` | #2 | **2.0** | Reject | S:0 Exp:0 Edu:10 O:5 ML:N/A | `6e8a80ed9681` | gemini-3.1-flash-lite | 3.39s |
| `david_marketing_specialist.pdf` | #3 | **2.0** | Reject | S:0 Exp:0 Edu:10 O:5 ML:N/A | `6e8a80ed9681` | gemini-3.1-flash-lite | 3.27s |
| `david_marketing_specialist.pdf` | #4 | **2.0** | Reject | S:0 Exp:0 Edu:10 O:5 ML:N/A | `6e8a80ed9681` | gemini-3.1-flash-lite | 7.62s |
| `david_marketing_specialist.pdf` | #5 | **2.0** | Reject | S:0 Exp:0 Edu:10 O:5 ML:N/A | `6e8a80ed9681` | gemini-3.1-flash-lite | 4.56s |

**Summary Metrics:**
- **Evaluations Executed:** 15 real Gemini calls (Cache hits: 0)
- **Standard Deviation:** `0.00` across all 3 CVs
- **Verdict Agreement:** `100.0%` (0 verdict changes)
- **Reasoning Text Hash:** Identical per document across runs, demonstrating deterministic extraction.

---

## 3. Bulk Upload Concurrency Benchmark (10 CVs Simultaneously)

- **Endpoint:** `POST /api/jobs/{id}/candidates/upload` (single HTTP multipart payload containing 10 files)
- **Total End-to-End Time:** **24.82 seconds** (average ~2.48s per candidate)
- **Invalid File Rejections:** 4 files cleanly caught and rejected in 0.00s by magic bytes & extractor guards.
- **Completed Screenings:** 6 valid resumes parsed, evaluated by Gemini, deterministically scored, and persisted into the database.

# Error Handling and Edge-Case Verification Checklist

This document details the step-by-step test procedure for manually testing and verifying all reliability and error-handling requirements in the AI CV Screening Tool.

---

## Edge-Case Files Checklist

| Case ID | Test Scenario | Test Input / Action | Expected System Behavior | Pass/Fail Criteria |
|---|---|---|---|---|
| **ERR-01** | Empty File | Upload `sample_cvs/empty.pdf` (0 bytes) | Upload drawer displays error tag: `"File is completely empty (0 bytes). Please upload a valid CV."` | **PASS** if rejected without crash, clear message shown. |
| **ERR-02** | Unsupported Extension | Upload a `.txt`, `.exe`, or `.png` file | Upload rejected before processing: `"Unsupported file format '.xyz'. Only PDF and DOCX files are allowed."` | **PASS** if 400 status returned, friendly message displayed. |
| **ERR-03** | Disguised Fake Extension | Upload `sample_cvs/fake.pdf` (plain text disguised as PDF) | Server checks magic bytes (`%PDF-`) and rejects file: `"Could not read this PDF. Please check the file is not corrupted."` | **PASS** if magic byte validator blocks file. |
| **ERR-04** | Oversized File (> 5MB) | Upload any PDF or DOCX file > 5MB | Server rejects file: `"File exceeds maximum size of 5MB"` | **PASS** if rejected without server memory spikes. |
| **ERR-05** | Batch Limit (> 20 Files) | Select and upload 21 files simultaneously | Server returns 400 Bad Request: `"Too many files. Maximum allowed per request is 20"` | **PASS** if batch rejected before processing. |
| **ERR-06** | Corrupted PDF | Upload a PDF with truncated byte stream | Extractor catches `PdfReadError` or `CorruptedFileError`: `"Could not read this PDF. Please check the file is not corrupted."` | **PASS** if candidate status set to "failed" with friendly text. |
| **ERR-07** | Password-Protected PDF | Upload `sample_cvs/password_protected.pdf` | Extractor catches encryption: `"This PDF is password-protected. Please upload an unlocked copy."` | **PASS** if user prompted to upload an unlocked copy. |
| **ERR-08** | Scanned / Image-Only PDF | Upload `sample_cvs/scanned_image.pdf` | Extractor detects < 40 readable characters: `"This appears to be a scanned document with no text. Please upload a text-based PDF or DOCX."` | **PASS** if scanned document warning is displayed. |
| **ERR-09** | Minimal Text (< 50 words) | Upload a resume containing only a single sentence | Processed with low scores across all dimensions or flagged with insufficient text notice. | **PASS** if score is objectively low (< 30) and no crash occurs. |

---

## AI & Connectivity Checklist

| Case ID | Test Scenario | Test Input / Action | Expected System Behavior | Pass/Fail Criteria |
|---|---|---|---|---|
| **AI-01** | Missing `GEMINI_API_KEY` | Set `GEMINI_API_KEY=""` in `.env` and restart | Application starts successfully. Health check returns `ai_configured: false`. Uploading CV displays: `"AI screening is not configured on this server. Please contact your administrator."` | **PASS** if server starts, no 500 crash, clean notification. |
| **AI-02** | Invalid / Expired API Key | Set `GEMINI_API_KEY="invalid-key-999"` | Candidate upload or health check reports: `"Gemini API authentication failed: Invalid or expired API credentials"`. Key string is never exposed in logs or UI. | **PASS** if error is classified as auth error without leaking secret. |
| **AI-03** | Gemini Quota Exceeded (429) | Simulate 429 response from Gemini | Exponential backoff retries automatically with jitter; if quota permanently exhausted, candidate status marked "failed" with retry button. | **PASS** if retries are attempted and UI displays human-readable error. |
| **AI-04** | Model Not Found (404) | Set invalid primary model name | System automatically switches to `GEMINI_FALLBACK_MODEL` (`gemini-3.1-flash-lite`) without user intervention and logs warning. | **PASS** if evaluation succeeds using fallback model. |
| **AI-05** | Network Down / Timeout | Disconnect internet during upload | Candidate status updates to `"failed"`. Candidate list shows red status dot and "Re-analyze" action button. | **PASS** if server stays healthy and candidate can be retried. |
| **AI-06** | Broken JSON from Gemini | Return unparseable string from model | Service triggers one-shot repair prompt sending error back to Gemini. If repair fails, handled gracefully without crashing. | **PASS** if no unhandled 500 traceback is thrown. |
| **AI-07** | Duplicate CV Upload | Upload `alice_fullstack_lead.docx` twice to the same job opening | SHA-256 hash match detects duplicate. Second upload reuses cached screening result instantaneously without calling Gemini API again. | **PASS** if cache hit is reported and API tokens saved. |

---

## System Resilience & Security Checklist

| Case ID | Test Scenario | Test Input / Action | Expected System Behavior | Pass/Fail Criteria |
|---|---|---|---|---|
| **SYS-01** | Stale Processing Recovery | Create candidate in `"processing"` state, kill server, restart | On startup `recover_stale_processing_candidates()` runs: candidate status is updated to `"failed"` with reason `"Server restarted during processing"`. | **PASS** if candidate is no longer stuck in an infinite processing spinner. |
| **SYS-02** | Uncaught Exception Handler | Trigger an unexpected server exception | Returns HTTP 500 with standardized envelope `{"error": {"code": "INTERNAL_SERVER_ERROR", "message": "..."}}`. Raw stack trace is suppressed. | **PASS** if no internal traceback is leaked to client. |
| **SYS-03** | Frontend Error Boundary | Force a React runtime rendering exception | React Error Boundary catches error and renders calm fallback screen: `"Something went wrong"` with `"Reload page"` and `"Dashboard"` buttons. | **PASS** if application does not show blank white screen. |
| **SYS-04** | Cross-User Tenant Isolation | User B accesses User A's jobs/candidates/exports | All endpoints return HTTP 404 Not Found. | **PASS** if User B cannot see or manipulate User A's data. |
| **SYS-05** | PII Cascade Deletion | Delete a job opening with candidates | All candidate records, score JSONs, and extracted resume text are permanently deleted from the database. | **PASS** if candidate queries return null after job deletion. |
| **SYS-06** | Formula Injection Sanitization | Candidate with formula cell (`=CMD(...)`) in CSV export | Export sanitizer prepends single quote (`'=CMD(...)`). | **PASS** if spreadsheet applications treat formula as plain text. |

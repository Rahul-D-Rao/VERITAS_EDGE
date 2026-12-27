# Three-Minute Executive Pitch Script — Veritas Edge
**Audience:** University Vice Chancellor / Enterprise CTO  
**Duration:** 180 seconds (3:00)  
**Format:** 1920 × 1080 landscape, featuring real screen recordings of Veritas Edge running locally on CPU.

---

## [0:00 – 0:20] 1. Opening & Problem (20s)
*Visual: Title card transitioning to a simple data-boundary diagram showing confidential campus records leaving for an external cloud API.*  
**Narration:**  
Every week, faculty, administrators, and enterprise teams upload sensitive PDFs—accreditation dossiers, student records, exam policies, internal contracts—into public cloud AI tools. Once that prompt leaves your campus network, you lose practical control over retention, auditability, and where that data travels.

## [0:20 – 0:45] 2. Why On-Device AI Matters (25s)
*Visual: Split comparison: Cloud AI vs. On-Device AI (local RAM + local SQLite/FAISS + zero outbound prompt traffic), plus balanced security note.*  
**Narration:**  
On-device AI flips that boundary. Veritas Edge runs an open-source language model with 3.8 billion combined parameters—Ministral 3 3B Instruct in Q4_K_M quantization—directly on a standard laptop CPU. Private documents never leave the device. To be transparent: local execution removes cloud-transmission risk, and pairs best with standard endpoint encryption, OS updates, and access controls.

## [0:45 – 1:00] 3. Product Introduction (15s)
*Visual: Reveal Veritas Edge Ask & Verify workspace at 1440×900.*  
**Narration:**  
Meet Veritas Edge—a local-first document intelligence workstation designed for high-stakes reading, verification, and institutional evaluation. No API keys, no monthly token bills, and no unverified black-box answers.

## [1:00 – 2:05] 4. Live Product Demonstration (65s)
*Visual: Real screen capture of the working app:*
1. *Select the 235-page B.Tech AI & Data Science R22 curriculum PDF (686 chunks indexed locally).*
2. *Ask: "Compare R22 total and PCC credits against the AICTE Model Curriculum recommendations."*
3. *Click the verified `Page 18` citation chip to snap the live PDF viewer directly to the credit summary table.*
4. *Open the Retrieval Trace tab to show dense FAISS + BM25 RRF scores.*
5. *Ask an unanswerable question: "What is the annual tuition fee and hostel fee charged for students in INR?" — watch the assistant explicitly abstain.*  
**Narration:**  
Here is the live assistant running locally over a 235-page public B.Tech AI and Data Science curriculum. I ask it to compare R22 total and Professional Core credits against AICTE recommendations. Within seconds, it returns the exact figures—161 versus 163 total credits, and 53 versus 59 PCC credits—backed by a verified Page 18 citation. One click opens the exact page in the built-in PDF viewer, and the Retrieval Trace exposes why that passage was selected. Now I test its honesty with a question absent from the document: tuition and hostel fees. Instead of hallucinating a number, Veritas Edge explicitly abstains.

## [2:05 – 2:30] 5. Performance & Evaluation (25s)
*Visual: Evaluation Lab & Before/After Experiment view showing real measured metrics and the 1-variable comparison (Dense FAISS vs. Hybrid BM25+RRF).*  
**Narration:**  
We measured the system rigorously on a 25-question benchmark—10 easy, 10 hard, and 5 unanswerable questions—capturing real accuracy, abstention rate, citation validity, latency, and peak RAM. When we isolated exactly one variable—switching retrieval from dense FAISS to hybrid BM25 plus Reciprocal Rank Fusion—Recall@4 jumped from 85% to 90%, directly recovering missed summary tables like page 18 without touching the model.

## [2:30 – 2:50] 6. University & Enterprise Value (20s)
*Visual: 25 Indian State Private Universities ranking table & Excel formula scorecard export.*  
**Narration:**  
We paired the platform with a scored public-data assessment of 25 UGC-listed Indian State Private Universities—ranking leaders like Shiv Nadar University, Chandigarh University, Plaksha University, Amity Noida, and PES University on a 100-point AI-readiness rubric. For a Vice Chancellor or CTO, that means private document intelligence you can pilot on existing laptops before committing cloud budget.

## [2:50 – 3:00] 7. Closing (10s)
*Visual: Clean Veritas Edge closing lockup: Local-first · Citation-verified · Open-weight.*  
**Narration:**  
Private by architecture. Verifiable by citation. Measured by evidence. Let's pilot Veritas Edge on one real campus workflow next week.

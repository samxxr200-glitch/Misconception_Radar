# Misconception Radar
### The Future of Education Challenge: AI Internship Case Study (Taleemabad R&D)

**Muhammad Sameer** · November 2026

Personality test (16Personalities): **ENFP-A (Campaigner)**, [view result](https://www.16personalities.com/profiles/enfp-a/m/bplwvauaj)

Code: available on request · Demo video: `misconception_radar_demo.mp4` (uploaded with this submission) · Experiment log: `results/experiment_results_gemini.xlsx`

---

## TL;DR

Teachers mark *who* got a question wrong, but rarely see *why*, and the *why* decides what to teach tomorrow. Many maths errors are not random. A child who writes **642 − 357 = 315** is faithfully running a wrong procedure (taking the smaller digit from the larger in each column), and more practice just reinforces it.

**Misconception Radar** takes photos of a class's worksheets and returns:
1. The class's top misconceptions, with evidence.
2. Which students share each one, so they can be taught as a small group.
3. A 10-minute, chalkboard-only reteach activity for each, in English or Urdu.

Its central design choice: **the AI reads and suggests, code grades and counts, the teacher decides.** A vision model only *transcribes* answers. Exact code grades them, and a "buggy-procedure simulator" recognises known misconceptions by reproducing the exact wrong answer each faulty method produces. An LLM is used only for errors no rule explains, and those are always flagged for the teacher to review.

---

## 1. Problem identification & innovation

### 1.1 The problem
In a Pakistani government primary classroom, one teacher may have 40–60 children. After a test, the teacher can see a mark per child. What they can't easily see is the pattern behind the marks:

- Are 15 children wrong on subtraction for the *same reason*?
- Which 4 children add fractions "top + top, bottom + bottom"?
- Is a wrong answer a careless slip (ignore it) or a systematic misconception (reteach it)?

Working this out by hand means re-reading every wrong answer and inferring the method behind it. That is diagnostic work teachers are rarely trained for and never have time for. So the default response is to re-explain the whole topic to the whole class, which wastes time for children who understood it and doesn't address the specific wrong idea for those who didn't.

### 1.2 Why it is worth solving
- **Learning levels are low and falling.** ASER Pakistan 2023 data reported in the press put Grade 5 students able to do two-digit division (a Grade 2–3 skill) at about **46% nationally, down from about 51% in 2021** (as reported in the press; see Sources). Most of the gap is foundational. Children move up grades carrying wrong procedures that later topics build on.
- **Misconceptions are systematic, which means they can be diagnosed.** Brown & Burton (1978) showed that many children's subtraction errors come from consistent "buggy" procedures rather than random mistakes. Ashlock's *Error Patterns in Computation* catalogues these patterns for teachers. Steinle & Stacey documented "longer is larger" in decimals. A systematic error has a predictable answer, and a predictable answer can be detected automatically.
- **Diagnosis is what makes a re-teach effective.** Showing a child *why* their method fails ("take the smaller from the larger" gives 315, so check: does 315 + 357 = 642?) works better than repeating the correct method.

### 1.3 How it is addressed today
| Approach | What it does | Limitation for this problem |
|---|---|---|
| Teacher hand-marking | Right/wrong per item | No class-level pattern; diagnosis depends on teacher time and training |
| Large-scale assessments (ASER, national tests) | Population-level learning levels | Reported months later, aggregated; can't tell a teacher what to do tomorrow |
| Auto-grading tools (e.g. Gradescope-style, OMR, photo-math solvers) | Score answers; solvers show the *correct* method | Stop at marks, or help students copy answers; don't explain the *wrong* method |
| Tutoring/LLM chatbots (Khanmigo-style) | 1:1 student help on a device | Need a device per child; the teacher gets no class-wide diagnosis |
| Taleemabad's teacher tools (Rumi WhatsApp teaching companion, Lesson Genie lesson plans, classroom-audio AI coaching) | Support the teacher's *teaching*: planning and practice | Focus on what the teacher does, not on diagnosing what students *wrote* |

A relevant finding: EdTech Hub's rapid evaluation of AI-generated lesson plans in Islamabad (NIETE × Taleemabad; about 4,000 teachers and 98,000 students) found gains in consistency and time saved, but that **flexibility and teacher agency remained crucial**. Without room for professional judgement, even good resources risk being under-used. I took this as a design constraint: the tool should *inform* the teacher's judgement, not replace it.

### 1.4 The gap, in one sentence
> Teachers get marks, not diagnoses. No low-cost tool turns a stack of ordinary paper worksheets into "these 4 children share this misconception, and here is a 10-minute way to fix it tomorrow."

### 1.5 My approach and why it's different
1. **Diagnosis, not grading.** The output is misconceptions and student groups, not marks.
2. **Buggy-procedure simulation instead of trusting the LLM.** For each question, the system runs known *wrong* procedures and predicts the exact wrong answer each one would produce. If a student's answer matches, the diagnosis is exact and explainable ("315 is what *smaller-from-larger* produces").
3. **The LLM is limited to what it's good at.** It reads handwriting and suggests labels for unexplained errors. It never decides correctness and never counts, which are the two things LLMs are unreliable at.
4. **Consistency is evidence.** A child showing the same misconception on two items is flagged *consistent*. One wrong item could be a slip.
5. **Teacher in the loop.** Every AI-suggested label and every unclear reading is flagged for review, and the report updates from the teacher's corrections. Those corrections are also the training data for the in-house model I propose in Q3.
6. **Built for the real classroom.** It uses paper worksheets and the teacher's phone camera (no device per child), and suggests activities that need only a chalkboard and matchsticks, in Urdu or English.

I have not yet validated this with practising primary teachers. That is the first thing I would do next (see §3.8).

---

## 2. AI model knowledge & technical understanding

### Landscape (how I think about the categories)
| Category | What it's for | Examples I'd consider |
|---|---|---|
| **LLMs** | Reasoning, writing, planning | Claude (Opus/Sonnet/Haiku), GPT, Gemini Pro |
| **Multimodal (vision-language)** | Reading images, documents, handwriting | Claude, GPT, Gemini (native image input); open: Qwen-VL family, InternVL, Gemma |
| **STT / TTS** | Voice in/out (key for low-literacy users and Urdu) | Whisper family (STT), Urdu-tuned Whisper checkpoints; open TTS (e.g. MMS-TTS) |
| **Computer vision** | Detection, OCR, layout | YOLO-family detectors, PaddleOCR, TrOCR |
| **Image/video generation** | Visual content | Diffusion models (Stable Diffusion/Flux family), Veo/Sora-style video |
| **Embeddings & rerankers** | Search/RAG over curriculum content | Multilingual embedding models (e.g. BGE-M3), cross-encoder rerankers |
| **SLMs** | Cheap/offline/on-device | Phi, Gemma, Qwen small models, Claude Haiku-class APIs |
| **Coding/agentic** | Tool use, multi-step work | Claude Code, Codex-style agents, Cursor |

*(Exact version numbers change monthly; I checked current model lists while building but would re-check on the day of any decision.)*

### Q1. Model selection for a reasoning, tool-using, multi-step agent

**Shortlist:** Claude Opus 5.5 (and Sonnet 5.5 as a cheaper tier), OpenAI's current GPT flagship, Gemini's current Pro model, and one or two open-weight models (the Qwen and DeepSeek families, or OpenAI's gpt-oss) for privacy or self-hosting.

**How I'd compare them.** For agents, published leaderboards are a starting filter, not the decision. The relevant public benchmarks are agentic ones rather than trivia: **SWE-bench Verified** and **Terminal-Bench** (multi-step tool use in real environments), **τ²-bench** (tool use with a simulated user and policies), **BFCL** (function-calling correctness) and **GAIA** (multi-step research). Beyond benchmarks I'd score:

| Criterion | Why it matters for agents |
|---|---|
| Tool-call reliability (valid arguments, no invented tools, stops when done) | One bad call can derail a 20-step run |
| Long-horizon consistency | Error compounds per step: 95% per-step reliability gives about 36% success over 20 steps |
| Instruction and format adherence (structured output) | The agent is part of a software pipeline |
| Cost *per completed task* (not per token) | A cheaper model that needs 3 retries isn't cheaper |
| Latency, rate limits, context window | User experience and throughput |
| Data handling (residency, retention, child data) | Non-negotiable in education |
| Urdu / code-switching quality | Specific to Pakistan |

**Strengths and weaknesses as I understand them (to be validated on our own tasks):**
- **Claude (Anthropic):** strong at agentic coding and long multi-step tool use, follows instructions closely, structured outputs, adjustable effort levels for trading cost against depth. Weaknesses: the top tier is pricier, and it has no open weights or self-hosting.
- **GPT (OpenAI):** strong general reasoning, a mature tool ecosystem and wide adoption. Weaknesses: frequent model churn means re-validation, and it is closed.
- **Gemini (Google):** very long context, strong native multimodality (video, audio), competitive pricing and a free tier for prototyping. Weaknesses: in my experience tool-use behaviour is less consistent across versions, and the docs and model lists change fast.
- **Open-weight (Qwen, DeepSeek, Llama, gpt-oss):** self-hostable, private, no per-token cost at scale, and fine-tunable. Weaknesses: usually behind frontier models on long agentic tasks, and you own the serving, safety and evaluation.

**My choice:** For a production agent where reliability matters most, I'd **start with Claude Opus 5.5** (the strongest option I know of for long tool-using workflows), but I'd only commit after a two-week bake-off on 30–50 of our own real tasks. I'd then **route** easy steps to a cheaper tier (Sonnet or Haiku) and keep an **open-weight fallback** for sensitive data. The decision rule is: highest task success rate within the latency and cost budget, measured on our own tasks.

### Q2. Two models, similar results, one faster and cheaper: which is better?
"Similar results" usually means similar *average* results on a *small* sample. I'd check four things before believing it:

1. **Build a task-specific eval set** from real inputs (for my prototype, photos of real worksheets), including the hard tail: messy handwriting, crossed-out answers, rotated photos. Label it by hand.
2. **Measure what matters, not just accuracy.** In Misconception Radar the worst error isn't a misread, it's **auto-correction**: the model "reading" a child's wrong answer as the right one, which silently hides the misconception. My eval tracks this separately (`autocorrect_rate`). Two models with equal accuracy can have very different rates of *dangerous* errors.
3. **Check variance and consistency.** Run each item several times. A model that's right 90% of the time but changes its answer between runs is worse than its average suggests.
4. **Count the full cost per correct result:** API cost + latency + the cost of human review for errors + retries.

**When I'd pick the slower, more expensive model:**
- When errors are expensive or invisible: student assessment, health, finance, anything where a wrong output looks plausible.
- On the hard tail, if the cheaper model degrades on difficult cases even though the averages match.
- In long multi-step agent runs, where small per-step differences compound.
- When volume is low (cost difference negligible) or the job runs overnight in batch (latency irrelevant).
- **As part of a cascade:** cheap model first, escalate to the expensive one only when the cheap one is unsure (e.g. `legibility: unclear`). This often gets most of the quality at a fraction of the cost.

My experiment in §3 applies exactly this method to real vision models.

### Q3. In-house GPU: what I'd build

**Product: "Radar On-Prem", a private, Urdu-capable model that reads and diagnoses student work at national scale.**

1. **What and why.** Misconception Radar, scaled from one classroom to thousands of schools, and extended to Urdu-script answers and more subjects. The prototype uses third-party APIs. At scale that creates three problems: **cost** (millions of notebook pages), **privacy** (children's work leaving the country for foreign APIs), and **capability** (frontier models are weaker on Urdu-script handwriting and children's writing than on adult English).

2. **Why a GPU helps.**
   - Fine-tuning on our own data (Pakistani children's handwriting, local worksheet formats) isn't possible with closed APIs and is cheap with QLoRA on one large GPU.
   - Cost: at high volume, a fixed GPU cost beats per-page API pricing. I'd compute the break-even as `pages/month × API cost/page` vs. `GPU amortisation + power + ops`, using the per-page token counts from my eval.
   - Data stays on our servers, which matters for child data.

3. **Models and architecture.**
   - **Reader:** an open vision-language model in the 7–8B range (Qwen-VL family or InternVL) fine-tuned with LoRA/QLoRA for *transcribe-don't-solve* reading of children's handwriting. As a baseline, a specialist OCR stack (layout detection + TrOCR-style handwriting recognition) to compare against.
   - **Diagnoser:** keep the deterministic bug simulator; a small instruction-tuned LLM (7–14B) for unexplained errors and Urdu reteach text.
   - **Serving:** vLLM for batched inference, a job queue, and a WhatsApp/web front end for teachers.

4. **Existing, fine-tuned or from scratch?** **Fine-tune existing open models.** Training from scratch would need far more data and compute than we have and wouldn't beat a fine-tuned pretrained model at this scale. The key asset is **data**, and the product generates it: every time a teacher corrects a reading or a label in the review screen, that becomes a labelled training example. The teacher-in-the-loop design doubles as a data flywheel.

5. **Technical architecture.**
   ```
   Teacher phone (camera, offline queue) ──► API gateway ──► job queue
        ──► GPU worker: page detection → VLM reader (fine-tuned) → JSON answers
        ──► CPU: grading + bug simulator + aggregation
        ──► GPU worker: small LLM for unexplained errors + reteach drafting (Urdu/English)
        ──► Teacher report (WhatsApp/web)  ──► teacher corrections ──► training set ──► periodic LoRA re-train + eval gate
   ```

6. **Hardware.** For R&D and fine-tuning: a single 48 GB-class GPU, or 2×24 GB, is enough for QLoRA on a 7–8B VLM. For production serving: 1–2 80 GB-class data-centre GPUs, plus 128 GB+ RAM and a few TB of SSD for images and datasets. Start with one machine and scale out only when queue latency requires it.

7. **What makes it different.** Diagnosis instead of marks; exact, explainable rules plus an LLM only where needed; trained on local children's handwriting; private by default; and it improves from teachers' own corrections.

8. **First feasibility step.** Collect **200 labelled worksheet photos** from 3–4 real classrooms. Benchmark an open VLM zero-shot against the API models from §3 on read accuracy and auto-correct rate. Then QLoRA-fine-tune on about 150 and test on the remaining 50. Success criterion: the fine-tuned open model matches the API models on read accuracy with an auto-correct rate at or below theirs. If it does, the in-house path is viable.

---

## 3. Practical prototype

### 3.1 What I built
A working web app (Python + Streamlit) plus an evaluation harness:
- **Worksheet + answer key:** a 10-question Grade 5 diagnostic, where every question is chosen to expose a well-documented misconception (borrowing in subtraction, adding fractions, decimal size, place-value zero in multiplication, order of operations, place value, decimal multiplication). It comes with a printable PDF.
- **Pipeline:** photo → *transcribe-only* vision read → exact grading → buggy-procedure matching (10 misconceptions) → LLM labelling of unexplained errors (flagged) → teacher review table → class report (top misconceptions, student groups, consistency) → reteach activities (English/Urdu).
- **Evaluation harness:** runs several models over labelled photos and writes an Excel log of read accuracy, **auto-correct rate**, diagnosis accuracy, latency and cost.
- **Test data:** a generator for labelled synthetic sheets (12 fictional students with planted misconceptions, slips and a blank) to test the pipeline before real data.

### 3.2 Technologies and why
| Choice | Why |
|---|---|
| **Python** | Fastest to prototype; best AI library support |
| **Claude (Anthropic API)** with **structured JSON output** | Strong vision and instruction-following; structured output means the pipeline gets valid JSON every time instead of parsing free text |
| **Gemini API** | A second provider for a fair comparison, with a free tier |
| **Deterministic Python rules** for grading and bug matching | Exact, explainable, free, and testable. LLMs shouldn't do arithmetic or counting |
| **Python `fractions.Fraction`** for grading | Exact comparison: `2/6` vs `5/6`, `0.50` vs `0.5`, with no floating-point surprises |
| **Streamlit** | A usable teacher UI in one file, with an editable review table |
| **pandas + openpyxl** | Experiment logs as Excel for reviewers |

### 3.3 What I built myself vs. with AI assistance
I used an AI coding agent (**Claude Code**) heavily, as the brief encourages. To be specific:
- **Mine: the idea and how to build it.** I identified the problem (teachers see *who* is wrong but not *why*) and came up with Misconception Radar as the answer. I decided how it should work: photos of ordinary paper worksheets in; the AI only reads the handwriting; code grades the answers and matches them against known wrong procedures; the teacher reviews anything uncertain; and the output is student groups plus a short, chalkboard-only reteach activity in English or Urdu. I directed the build step by step, reviewed what came out, and pushed for changes where results weren't good enough.
- **AI-assisted: the implementation.** Claude Code wrote nearly all of the code from that direction. It also helped with the research, drafted this document, ran the model evaluation and recorded the demo video. The failures in §3.5 (unavailable model names, overloaded models, the 4-minute read, the exhausted quota) came up while we ran it for real, and the fixes were made together.
- **How the output is checked.** The buggy-procedure simulators are tested against hand-worked examples (e.g. 503 − 278 gives 375, 335 and 325 under the three subtraction bugs) in `tests/test_core.py`. Model quality is measured against labelled sheets rather than taken on trust (§3.6).
- I have gone through the whole system and can explain how it works. The core logic is about 400 lines in `radar/bugs.py` and `radar/pipeline.py`.

### 3.4 Technical challenges
1. **LLMs "helpfully" correct children's mistakes.** A vision model asked to read `642 − 357 = 315` is tempted to output 285, because it knows the answer. That would erase exactly the signal the product exists for. Mitigations: a transcribe-don't-solve prompt with the reason explained; never asking the model whether an answer is right; and measuring the auto-correct rate as a separate metric.
2. **Ambiguity between slips and misconceptions.** One wrong answer could be either. I addressed this by (a) matching exact predicted answers from wrong procedures, and (b) marking a misconception *consistent* only when a student shows it on two or more items. That's why the worksheet has paired questions (Q1/Q2, Q3/Q4, Q5/Q6).
3. **Predictions that coincide with the right answer.** The "can't borrow across zero" bug produces the *correct* answer when there's no zero to borrow across (Q2). Without handling this, correct students would be mislabelled. The simulator now discards any prediction equal to the correct answer, and a unit test covers it.
4. **Exact maths comparison.** `2/6` is numerically `1/3` but is a *different misconception signal* than `1/3`. Grading compares by value; transcription accuracy compares the normalised string.
5. **Review UI state bug.** In the teacher review table, clearing the "needs review" flag after an edit made rows disappear from the filtered view, which risked Streamlit applying edits to the wrong rows. I fixed it by tracking "reviewed" separately so the view stays stable.

### 3.5 What failed during experimentation
- **Synthetic test sheets that looked crossed out.** My first generated sheets drew handwritten answers *on* the answer line, so several looked struck through. Since the reader is told to ignore crossed-out answers, this would have caused fake failures that said nothing about the model. I caught it by inspecting the images and moved answers above the line. Lesson: inspect your test data before trusting results.
- **Rules alone are not enough.** With a perfect reader (ground-truth transcriptions), the rule engine labelled **32 of 35 wrong answers (91.4%)** correctly. The 3 misses were the deliberate careless slips and one unknown error, which no rule can explain. That's why the LLM labelling step exists. *Caveat: the synthetic sheets were generated with the same bug simulators, so the 91.4% verifies the code, not real-world validity.*
- **Model names I assumed didn't exist.** My first real call used `gemini-flash-latest` and got a 404. Listing the models available to my API key showed that neither that alias nor `gemini-2.5-flash` was available. I switched to names taken from the API's own model list, and the app now turns a 404 into a readable message instead of a stack trace.
- **The newest model was overloaded.** `gemini-3.8-flash` returned `503 UNAVAILABLE` ("high demand") on every attempt. I added retries with backoff (3 s, 8 s, 20 s) for 429/500/503 errors and fell back to `gemini-3.5-flash`.
- **The first successful read took 4 minutes.** `gemini-3.5-flash` read the first sheet perfectly but took **245.7 s**, which is unusable for a teacher with 40 sheets. Transcription doesn't need deep reasoning, so I set the model's `thinking_level` to `low`. In the full run afterwards, reads took **28–59 s per sheet (mean 36.7 s)**. *Caveat: server load also differed between those runs, so I can't attribute the whole speed-up to the setting.*
- **Even with retries, the free tier dropped sheets.** `gemini-3.5-flash-lite` still failed on 3 of 12 sheets with 503 errors after four attempts. In a real deployment, a failed sheet must be shown to the teacher and re-queued, never silently skipped. The app already reports failures per sheet.
- **The evaluation used up the daily free quota.** After the 12-sheet comparison, `gemini-3.5-flash` returned `429` (quota exceeded) for the rest of the day. My recording script then waited forever for reteach activities that the app had replaced with an error message. I fixed the script to stop on either the result or an error, and recorded the demo video with `gemini-3.5-flash-lite` for both steps. Lesson: on a free tier, quota is a design constraint, not an afterthought.
- **One wrong AI label.** Hira wrote 16 for Q8 (correct answer 18), a careless slip. `gemini-3.5-flash` labelled it OTHER ("doesn't match a typical slip"). The answer was still flagged for teacher review, which is the safety net working as designed.

### 3.6 Model comparison results
Run: `python eval/run_eval.py --models gemini:gemini-3.5-flash gemini:gemini-3.5-flash-lite` on the 12 labelled synthetic sheets (120 answers, 35 of them truly wrong). Full per-answer log: `results/experiment_results_gemini.xlsx`.

| Model | Sheets read | Read accuracy | Auto-correct rate ↓ | Diagnosis accuracy | Latency/sheet | Tokens/sheet (in/out) | Cost (12 sheets) |
|---|---|---|---|---|---|---|---|
| perfect reader (rules only, no LLM) | 12/12 | 100% | 0% | 91.4% (32/35) | n/a | n/a | $0 |
| `gemini-3.5-flash` | 12/12 | **100%** (120/120) | **0%** | **97.1%** (34/35) | 36.7 s | ~1,515 / ~300 | $0 (free tier) |
| `gemini-3.5-flash-lite` | **9/12** (3 × 503) | 100% (90/90) | 0% | 100% (30/30) | **6.9 s** | similar | $0 (free tier) |

**What this means.**
1. **Both models transcribed every answer exactly as written and never "corrected" a child's wrong answer** (auto-correct rate 0%). That was the risk I worried about most. On clean synthetic handwriting, reading is a solved problem for both.
2. **The models only made a difference on 3 of 35 wrong answers.** The exact rules labelled the other 32 identically for both. So "97.1% vs 100%" is one answer on a sample of three, which is not evidence that Lite is better at diagnosis.
3. **Using the Q2 reasoning, I'd pick Flash-Lite as the default reader, but only with a fallback.** It is about 5× faster at the same measured quality, but its free-tier reliability was worse (3 failed sheets). Next I'd build a cascade: Lite reads first, any failure or `unclear` reading escalates to Flash, and diagnosis of unexplained answers stays on the stronger model, because that is where judgement matters and volume is tiny.
4. **These numbers say nothing about real children's handwriting.** The sheets use computer handwriting fonts. Real photos (§3.8) are the experiment that matters.

### 3.7 How I resolved the challenges
Covered in §3.4 and §3.5. The common principle was to **move every decision that can be exact out of the LLM**, and to **measure the dangerous error separately** instead of hiding it in an average.

### 3.8 With one more week
1. **Real data:** print the worksheet and collect 30–50 real Grade 4–5 sheets (with consent and names removed), then re-run the comparison. Synthetic handwriting is far too neat.
2. **Talk to 5 teachers:** watch them use the review screen, and find out whether the groups and activities are actually usable in a 40-minute period.
3. **Cascade:** cheap model first, escalate only `unclear` readings to the stronger model, then measure the cost and quality trade-off.
4. **Read the working, not just the answer:** diagnose from borrow marks and crossed-out digits, which carry far more signal.
5. **Teacher-authored worksheets:** let a teacher photograph any worksheet and its answer key, with the system proposing which misconceptions each question can detect.
6. **WhatsApp delivery:** teachers already use WhatsApp, so send photos in and get the report and Urdu voice-note activities back.

---

### Sources
- ASER Pakistan 2023 results as reported in *Dawn* and compiled at stateofchildren.com (Grade 5 two-digit division: about 46% in 2023 vs about 51% in 2021). These are secondary reports of the ITA/ASER national survey.
- Aslam, N., Qureshi, G., & Hassan, S. M. (2025). *AI in the Classroom: A rapid evaluation of AI-generated lesson plans* (EdTech Hub), on NIETE × Taleemabad.
- EdTech Hub (2026), *Behind the Screen: Teachers Co-Designing WhatsApp AI Tools* (Taleemabad Lesson Genie).
- MIT Solve, Taleemabad "Digital AI Coach" entry (classroom-audio feedback for teachers).
- Brown, J. S., & Burton, R. R. (1978). Diagnostic models for procedural bugs in basic mathematical skills. *Cognitive Science*, 2(2), 155–192.
- Ashlock, R. B. *Error Patterns in Computation: Using Error Patterns to Help Each Student Learn.* Pearson.
- Steinle, V., & Stacey, K. Research on students' decimal misconceptions ("longer is larger").

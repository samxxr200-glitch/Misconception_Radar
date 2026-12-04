Misconception Radar: from marks to diagnoses

Problem I identified: Teachers can see *who* got a question wrong, but rarely *why*, and the why decides what to teach tomorrow. Many maths errors are systematic rather than random (Brown & Burton, 1978). A child who writes 642 − 357 = 315 is running a wrong procedure (taking the smaller digit from the larger), and repeating the topic doesn't fix it. In a 40–60-student Pakistani classroom, no teacher has time to work out the pattern behind every wrong answer. Learning levels make this urgent: ASER 2023 data puts Grade 5 two-digit division at about 46% nationally, down from about 51% in 2021.

Gap: Existing tools grade (marks), tutor one child at a time (needs devices), or support the teacher's planning and practice (including Taleemabad's Rumi and Lesson Genie). None turns a stack of paper worksheets into "these 4 children share this misconception; here is a 10-minute fix for tomorrow."

What I built: A working prototype (Python + Streamlit). The teacher photographs worksheets, and the app returns the class's top misconceptions with evidence, the students grouped by misconception, and a chalkboard-only 10-minute reteach activity per misconception, in English or Urdu.

Key design decision: the AI reads and suggests, code grades and counts, the teacher decides.
- A vision model (Claude / Gemini) only transcribes answers. It is told never to correct a wrong answer, because a "helpful" correction would hide the misconception.
- Exact code grades the answers against the teacher's key.
- A buggy-procedure simulator recognises 10 documented misconceptions by reproducing the exact wrong answer each faulty method produces. This makes the diagnosis precise and explainable.
- An LLM labels only the errors no rule explains, and every such label is flagged for teacher review. Teacher corrections update the report, and would later become training data.
This follows EdTech Hub's finding from the NIETE × Taleemabad lesson-plan evaluation that teacher agency is crucial.

Evaluation: I built a harness that compares models on labelled worksheet photos and logs read accuracy, diagnosis accuracy, latency, cost, and the dangerous error separately: the auto-correct rate (wrong answers "read" as right). With perfect transcription, the rule engine alone labelled 91.4% of wrong answers; the rest (slips, unknown errors) need the LLM step. On the 12 labelled sheets, Gemini 3.5 Flash read all 120 answers exactly as written (100%, 0% auto-corrected) with 97.1% diagnosis accuracy at ~37 s per sheet. Gemini 3.5 Flash-Lite matched that quality about 5× faster (~7 s) but lost 3 of 12 sheets to free-tier overload errors, so the next step is a cascade: Lite first, Flash as fallback. These are synthetic sheets; real children's handwriting is the next experiment.

AI-use disclosure: The idea and the design of how it works are mine. Claude Code wrote nearly all of the code and drafted the write-up under my direction, and I can explain how the system works. Details are in the attached PDF, §3.3.

Q1–Q3 (model selection, model evaluation, in-house GPU proposal "Radar On-Prem": a fine-tuned open vision model for children's Urdu/English handwriting with a teacher-correction data flywheel) are answered in full in the attached PDF.

Links:
- Code: available on request
- Demo video: misconception_radar_demo.mp4 (uploaded)
- Attached: case study PDF, experiment_results_gemini.xlsx

# Loom 1 — hiring team (5 minutes)
- 0:00–0:40: Show the brief and explain repetitive engineering questions and product selection. The goal is trustworthy structured data, not a generic PDF chatbot.
- 0:40–1:40: Show ingest.py and run `py ingest.py --input path/to/fde-datasheets.zip --manifest expected-datasheets.txt --output catalog.xlsx`. Explain geometry-based table extraction, wrapped rows, strict headers and numeric normalization. No LLM calls.
- 1:40–2:30: Open Products, Sources, Extraction audit and Coverage. Show 20 products, 466 table rows, 548 sourced values. Trace Orin NX Super TOPS to page 1. Explain blanks and mode distinctions.
- 2:30–3:20: Open ChatGPT with the workbook and agent prompt. Run question 3 in the branded Demo Pack. Show the six Jetson module matches, the two thresholds, and why Super-mode and FP4 values are separate.
- 3:20–4:20: Show missing Blox RAM, IGX power qualified by operation without a discrete GPU, unknown lifecycle and incompatible temperature metrics. Explain layout fragility and what an LLM could propose in production. Do not claim universal accuracy.
- 4:20–5:00: Describe versioned ingestion, layout adapters, automated checks, exception review and approved publication. Close with reproducibility and field-level evidence.

# Loom 2 — simulated prospect call (5 minutes)
- 0:00–0:45: Open the native ChatGPT conversation with the final workbook and agent instructions. “Thanks for joining. Today I'll show how your product catalog can help customers find answers and give Sales evidence they can check.”
- 0:45–1:30: Run query 1. Show base versus Super modes and the exact source page.
- 1:30–2:15: Run query 2. Explain memory and power tradeoffs without promising workload performance.
- 2:15–3:00: Run question 3 from the branded Demo Pack. Show the two thresholds and six matches. Exclude developer kits and partner systems.
- 3:00–4:00: Run question 4 from the branded Demo Pack. Discuss the J2012 lifecycle and airflow caveats, the conditional NRU-120S option, and the camera and environmental details Engineering should confirm.
- 4:00–4:30: Run question 5 from the branded Demo Pack. Show the assistant handing the India pricing and lead-time request to Sales.
- 4:30–5:00: “The difference is structured, product-specific answers with traceable evidence and explicit limits. We propose a pilot using your most common support questions, measuring verified answer accuracy, escalation rate and time saved.”

Use the five customer questions in `Rapidflare_NVIDIA_Marketplace_Demo_Pack.pdf`. Before recording, verify the five answers in native ChatGPT and check their PDF citations. Use the same workbook revision for both recordings, the repository, and the Demo Pack. Verify the two Loom links and repository access in a signed-out browser.

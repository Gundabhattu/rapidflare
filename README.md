# Rapidflare | NVIDIA Marketplace pre-sales demo

Project repository: [Gundabhattu/rapidflare](https://github.com/Gundabhattu/rapidflare).

## Run the ingestion pipeline
Python 3.10+; no API keys, network calls or LLMs required. From this directory:

```bash
py -m pip install -r requirements.txt
py ingest.py --input path/to/fde-datasheets.zip --manifest expected-datasheets.txt --output catalog.xlsx
```
On macOS/Linux use `python3` instead of `py`. An extracted PDF folder is also accepted. The assignment manifest verifies the exact 20 PDF filenames for both input types. Omit the manifest for other batches that use the same layout. The bundled workbook writer runs without optional formatting packages. No source PDFs are committed.

The ingestion command writes the canonical `catalog.xlsx` and the browser's derived `public/catalog.json` from the same extracted records. Regenerate both with that command after changing the datasheets, then check their values and source evidence with `py -m unittest test_vercel.TestStaticDeployment.test_static_catalog_matches_the_workbook`.

## Workflow
```mermaid
flowchart TD
 A[PDF ZIP or folder] --> B[PyMuPDF page and table extraction]
 B --> C[Validate manifest, table headers and product identities]
 C --> D[Normalize structured specs and selected narrative facts]
 D --> E[Excel Products + Sources + Audit + Coverage]
 E --> F[Canonical catalog.xlsx]
 F --> G[Native ChatGPT demo using workbook and agent_prompt.md]
 F --> H[Derived public/catalog.json for local browser display]
 H --> I[Browser sends assistant question to local POST /api/ask]
 I --> J[app.py deterministic assistant returns answer and evidence]
```
AI assists development, independent review, and the native ChatGPT agent's reasoning. Ingestion is deterministic and uses no AI. It reads every table page and captures the title and introductory description. Unknown table layouts or duplicate fields fail explicitly.

The standalone local browser has one assistant implementation. `app.py` owns deterministic query interpretation, filtering, recommendations and source selection. The browser sends questions to `POST /api/ask` through the local application; it does not independently classify or answer questions. `public/catalog.json` remains the derived presentation copy of `catalog.xlsx`, used for catalog browsing and comparison. The browser requires the local Python server; this repository has not been deployed to Vercel.

## Catalog design and rationale
Products contains 20 product rows and 89 columns. All 466 specification table rows are preserved. Together with identities, descriptions, range endpoints, and 19 additional narrative extractions, the catalog has 548 cited values. Numeric RAM, performance, power and temperature fields support exact filters. Separate base/Super, TOPS/FP4/FP32, input voltage/system consumption/module envelope, and device ambient/module TTP/junction fields prevent false comparisons. I/O, camera interfaces, PoE, certifications, cooling and lifecycle support engineering design-in. Raw narrative preserves context that is not in the tables. Missing cells mean not listed in the extracted table, not zero or no. Manufacturer and device type are not inferred when absent.

Sources: one record per populated product field with normalized value, filename, 1-based PDF page, category and raw evidence. Range endpoints share the original range evidence. Extraction audit records per-document page/row/value counts; Coverage shows missingness per field. These are audit aids, not proof of semantic correctness.

## Review and limitations
All 20 PDFs use a common three-column grid; five partner documents span two pages. Table geometry preserves wrapped cells. The pipeline is not a general-purpose parser: scanned pages, borderless tables, merged cells, multiple products per table, different headings or reordered title blocks may fail. Targeted narrative rules extract conditional power, lifecycle horizon, ECC, part number, CPU architecture, PCIe generation, and selected performance and dimensional qualifiers. IGX Orin 700 power is scoped to operation without a dGPU. Other narrative details remain in Description. The pipeline leaves unlisted device types blank and does not reconcile claims across documents. Blox has no structured RAM value; storage must not be substituted. EOL is explicitly listed for TX2, NRU-120S and reComputer J2012. Unknown lifecycle is not proof of active status. Some performance bases are absent; compare listed figures with caution. A future schema should separate common product identity from typed module/system sub-tables, add explicit precision/sparsity and mode metadata, and distinguish not applicable from not provided. A production LLM could propose mappings for novel labels and extract narrative qualifiers with evidence, subject to deterministic validation and human approval; it is intentionally excluded here.

## Primary AI demo in native ChatGPT
1. Open a fresh ChatGPT conversation with file upload and data analysis available.
2. Upload the generated `catalog.xlsx`. Paste `agent_prompt.md` as the conversation instructions.
3. Ask the five customer questions in the [branded Demo Pack](Rapidflare_NVIDIA_Marketplace_Demo_Pack.pdf). Confirm the model used the workbook and check the PDF filenames, pages, and qualifications before recording. Earlier reference examples remain in [demo_queries.md](demo_queries.md).

This is the AI demonstration environment. It uses native ChatGPT conversation features and requires no project API key, model installation, or browser integration. The standalone browser is an optional offline viewer and rule-based assistant.

The Demo Pack contains edited, verified answers from the native ChatGPT demonstration and embeds the workbook. Use the README in this repository for the current run instructions; the PDF appendix is a snapshot. Use the same workbook revision in the repository and Demo Pack when replaying the questions.

## Scaling
Hash and version incoming PDFs, classify layouts, run template adapters in parallel, validate units and plausible ranges, queue exceptions for human review, track revisions and publish only approved changes. Use a relational product/spec/evidence store rather than Excel at enterprise scale. Add regression fixtures for wrapped rows, missing values, variants and contradictory data; monitor extraction coverage and answer citation accuracy.

## Optional local browser
The browser is a deterministic supporting interface, not the primary AI demo. Its assistant requests are handled by the same Python `app.py` implementation used locally; no external AI or API key is involved. From the project folder, install the requirements and start the server:

```bash
py -m pip install -r requirements.txt
py app.py
```

Open http://127.0.0.1:8501 in your browser if it does not open automatically. Keep the terminal running; Ctrl+C stops the server. Use `python3` instead of `py` on macOS/Linux. To use another workbook or port: `py app.py --catalog catalog.xlsx --port 8502`. After regenerating the workbook, restart the server. Run `py -m unittest discover -v` to run the full automated suite (23 tests currently pass). The server binds to localhost and is not publicly deployed.

- **Product assistant:** five sample questions, free-text input, per-cell PDF/page and raw evidence, visible constraints and unknowns. It is a deterministic rule-based query interpreter, not an LLM or a general-purpose natural-language agent. It recognizes a limited vocabulary; review the applied filters and use the explorer/compare view for other questions. Questions are handled independently (no conversational context).
- **Catalog explorer:** search by identity/family/manufacturer, filter platform/RAM/lifecycle, inspect all populated specifications and evidence.
- **Compare products:** choose any two products; show overview or all populated fields side by side.
For the Loom, demonstrate the five tasks in native ChatGPT. The browser can show the workbook-derived catalog and trace individual fields.

# Historical catalog examples

These earlier examples support regression testing. The five final questions and verified native ChatGPT responses are in the [Demo Pack](Rapidflare_NVIDIA_Marketplace_Demo_Pack.pdf).

## 1. Specification lookup
**Question:** What memory and AI performance does Jetson Orin NX 16GB offer in base and Super modes?
**Answer:** 16 GB LPDDR5; base maximum 100 TOPS, Super maximum 157 TOPS. Listed power envelopes are 10–25 W and 10–40 W respectively. These are mode-specific maxima, not guaranteed workload performance.
**Source:** NVIDIA_Jetson_Orin_NX_16GB_datasheet.pdf, p. 1.

## 2. Comparison
**Question:** Compare Jetson AGX Orin 32GB and 64GB for an AI design.
**Answer:** 32GB: 32 GB LPDDR5, 200 TOPS base, 241 TOPS Super, 15–40 W base and 15–60 W Super. 64GB: 64 GB LPDDR5, 275 TOPS, 15–60 W; no separate Super figure listed. Both list 204.8 GB/s memory bandwidth. Choose based on memory needs and power budget; benchmark the workload.
**Sources:** NVIDIA_Jetson_AGX_Orin_32GB_datasheet.pdf, p. 1; NVIDIA_Jetson_AGX_Orin_64GB_datasheet.pdf, p. 1.

## 3. Numeric filtering
**Question:** Which Jetson system-on-modules have at least 16 GB RAM and a listed base power envelope maximum of 30 W or less?
**Answer:** Three matches: Jetson Orin NX 16GB (16 GB, 25 W, 100 TOPS); Jetson Xavier NX 16GB (16 GB, 20 W, 21 TOPS); Jetson AGX Xavier 32GB (32 GB, 30 W, 32 TOPS). Orin NX Super reaches 40 W, so do not assume Super mode fits. Unknown power or memory cannot qualify.
**Sources:** NVIDIA_Jetson_Orin_NX_16GB_datasheet.pdf, p. 1; NVIDIA_Jetson_Xavier_NX_16GB_datasheet.pdf, p. 1; NVIDIA_Jetson_AGX_Xavier_32GB_datasheet.pdf, p. 1.

## 4. Use-case recommendation
**Question:** We need a fanless railway edge computer with four GMSL cameras, two PoE ports and operation from −20 to 60°C. What fits?
**Answer:** Vecow EAC-2100 is the documented match: fanless, four GMSL camera inputs, two PoE ports, −20 to 65°C (depends on power mode), 9–50 V input. Railway is a listed application domain; EN50155 and EN50121-3-2 are listed certifications. Confirm thermal conditions, camera compatibility and workload performance before design-in.
**Source:** Vecow_EAC_2100_datasheet.pdf, p. 1 (specifications and certifications), p. 2 (railway domain).

## 5. Unanswerable
**Question:** Can you guarantee delivery of 500 EAC-2100 units next month?
**Answer:** No. The catalog contains technical specifications, not live inventory, delivery commitments or lead times. Contact Sales for a quantity-specific quotation and availability confirmation.
**Source:** No supporting delivery data in supplied catalog.

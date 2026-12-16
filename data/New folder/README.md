# AMIRA intent dataset

These fixed CSV splits are for the XLM-RoBERTa intent classifier. The confidence threshold remains 0.6. No model was retrained, and no checkpoint or runtime configuration was modified. The reported saved and runtime label mappings match. This package keeps the 16 original label names and does not assign new numeric label IDs.

## Files

- `train.csv`, `validation.csv`, and `test.csv` contain the `text,intent` columns. Use the supplied split files directly so a random split does not mix related questions.
- `intents_cleaned.csv` is their full 1,182-row union in original source order.
- `split_manifest.csv` records the source CSV record, final label, family, split, and provenance in the same order as the cleaned dataset. Within each split CSV, rows follow the corresponding manifest order.
- `annotation_log.csv` traces all 1,306 input records and all 127 review flags. It retains original and cleaned wording, original and final label, editing rationale, disposition, and retained representative where applicable. Record numbering starts at 2, counting the header as record 1.
- `intents_original.csv` and `original_audit.zip` are byte-for-byte copies of the supplied inputs.
- `validation.json` records counts, family coverage, overlap checks, and SHA-256 hashes for the frozen CSVs and sources.

## Annotation decisions

| Question focus | Intent |
| --- | --- |
| General admission checklist, entry criteria, or whether a document must be submitted | Admission Requirements |
| Aid eligibility, scholarship application, vouchers, and aid validation | Scholarship Inquiry |
| Admission for an explicit transfer applicant, or credit evaluation in a transfer context | Transferee Inquiry |
| General steps to start or submit an application | Application Process |
| Obtaining an official record, issuance time, or an issuance fee | Registrar Concern |
| Estimated tuition, down payment, installment amount, or future cost breakdown | Tuition Inquiry |
| Payment channels, transaction problems, or general late-payment policy | Payment/Fee Concern |
| Existing bills, posted scholarship discounts, receipts, outstanding balances, or account-specific refunds | Treasury Concern |
| Exam coverage, booking, venue, materials, and exam fee amount | Entrance Examination |
| Explicit institutional or program comparison | Institutional USP / Program Comparison |

Records 64 and 213 moved from Tuition Inquiry to Payment/Fee Concern. Record 507 moved from Program Inquiry to Institutional USP / Program Comparison. The 16 transfer-process questions received explicit applicant context based on the original annotation and are marked `context_added`. Generic questions about submitting transfer credentials retain Admission Requirements when the text lacks an explicit transfer applicant. Edits to document questions ask whether submission is required without asserting school policy. There are zero newly generated rows. `wording_edited` and `context_added` distinguish edited source records from verbatim records.

The audit removed 25 normalized duplicates. A second pass removed 99 more records with matching cleaned text after Unicode compatibility, case, whitespace, and punctuation normalization. Duplicates were collapsed only when final labels agreed, and the earliest retained representative is recorded. Of the 1,182 retained records, 124 received wording edits and 16 received transfer-context edits.

## Split validation

| Partition | Rows |
| --- | ---: |
| Train | 926 |
| Validation | 128 |
| Test | 128 |

The split targets were approximately 80/10/10. Assignment balanced class and partition counts subject to intact families and class coverage. The 110 families group variants by question purpose, such as scholarship eligibility, document submission, or transfer credit evaluation. Program and strand substitutions share a normalized template key, including common aliases such as BS CS and BS Computer Science. Family links also incorporate original and revised wording for duplicate aliases. All 16 labels appear in each partition. The exported splits have zero overlap in source records, normalized final text, original or final program-slot template keys, and recorded families. Family assignment is based on the reviewed template rules, so the checks cannot rule out every possible semantic paraphrase.

Payment/Fee Concern has three validation rows and two test rows. The dominant payment-channel family is in training. Admission Requirements has three validation rows, while its test rows primarily assess the held-out program-checklist family. Report per-class support alongside scores. These are grouped holdouts from the same source dataset. They do not establish performance on independently collected student questions or prove what caused the current model's confusion. Exact prompts previously used during debugging were not supplied as a separate list, so prior exposure to individual test prompts could not be verified. Treat any known debugging prompts as development regression checks.

For the current checkpoint, use the 0.6 threshold to examine Admission Requirements, Scholarship Inquiry, and Transferee Inquiry errors on known development prompts. Track the predicted label, top scores, and fallback decision. On the frozen evaluation splits, report per-class precision, recall and F1, the confusion matrix, fallback coverage, and accuracy among accepted predictions. Reserve test results for final evaluation after model selection.

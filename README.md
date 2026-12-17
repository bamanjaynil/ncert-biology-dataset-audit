# NCERT Biology dataset audit

Use Python 3.12.10 and install PyMuPDF with `python -m pip install -r requirements.txt`.

Download the PDFs linked from [RAG Under Pressure’s dataset guide](https://github.com/opencodeiiita/RAGUnderPressure/blob/main/data/README.md). Use the chapter manifest and page registry from the upstream repository. Supply the dataset directory that directly contains `Class_11` and `Class_12`.

```text
python audit.py --dataset ../NCERT_RAG_DATA --manifest ../RAGUnderPressure/data/manifest.json --pages ../RAGUnderPressure/data/pages.jsonl
```

To exercise the missing-files check, point `--dataset` to an empty directory. Keep the two metadata arguments the same. The script prints each missing filename and exits with status 1. The audit reads files and prints counts, identifiers and discrepancies.

## Task 03 passage cleaner (`task03_clean.py`)

Run the baseline extractor from the `RAGUnderPressure` directory, then run `task03_clean.py` and validate both JSONL files:

```text
python scripts/extract_pages.py --dataset-root ../NCERT_RAG_DATA --output generated/task03-baseline.jsonl
python ../ncert-biology-dataset-audit/task03_clean.py --input generated/task03-baseline.jsonl --output generated/task03-improved.jsonl
python scripts/validate_retrieval.py --passages generated/task03-baseline.jsonl
python scripts/validate_retrieval.py --passages generated/task03-improved.jsonl
```

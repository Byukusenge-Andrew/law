# Raw Legislation Ingestion Folder

Place your raw statutory and regulation text files (.txt or .md) inside their corresponding Country and Language folders:

```
raw_legislation/
├── Rwanda/
│   ├── en/     ← Place English laws here (e.g. Law N° 007/2021)
│   ├── rw/     ← Place Kinyarwanda laws here
│   └── fr/     ← Place French laws here
```

Once files are placed, execute:
```bash
python update_corpus.py
```
This will automatically parse the texts, update your local SQLite database, sync your `metadata.json` language settings, and compile the `train_data.jsonl` dataset.

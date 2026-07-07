import json
import os

notebook_path = "fine_tune.ipynb"

if not os.path.exists(notebook_path):
    print("Error: fine_tune.ipynb not found.")
    exit(1)

with open(notebook_path, "r", encoding="utf-8") as f:
    data = json.load(f)

modified = False
for cell in data.get("cells", []):
    if cell.get("cell_type") == "code":
        source = cell.get("source", [])
        for i, line in enumerate(source):
            if 'login(token="hf_' in line:
                print(f"Found token on line: {line.strip()}")
                # Replace with env check
                source[i] = 'login(token=os.getenv("HF_TOKEN"))  # Requires HF_TOKEN env variable or interactive prompt\n'
                # Ensure os is imported in this source block if not already there
                has_os = any("import os" in l for l in source)
                if not has_os:
                    source.insert(0, "import os\n")
                modified = True
                break

if modified:
    with open(notebook_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print("Successfully stripped token and saved fine_tune.ipynb.")
else:
    print("No tokens found in fine_tune.ipynb.")

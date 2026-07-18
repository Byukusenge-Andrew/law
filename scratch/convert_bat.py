import os

for root, _, files in os.walk("."):
    # Avoid venv and .git
    if "venv" in root or ".git" in root:
        continue
    for file in files:
        if file.lower().endswith(".bat"):
            path = os.path.join(root, file)
            print("Converting:", path)
            with open(path, "rb") as f:
                content = f.read()
            # Replace LF with CRLF, and make sure we don't double CR
            content_crlf = content.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            with open(path, "wb") as f:
                f.write(content_crlf)
print("Conversion complete.")

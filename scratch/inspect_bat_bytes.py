with open("run_app.bat", "rb") as f:
    content = f.read()

print("File size:", len(content))
print("First 200 bytes:", content[:200])

lines = content.split(b"\n")
for i, line in enumerate(lines, 1):
    print(f"Line {i:2d}: {repr(line)}")

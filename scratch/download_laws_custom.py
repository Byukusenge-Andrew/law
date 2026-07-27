import os
import ssl
import urllib.request

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://google.com/"
}

# Create unverified SSL context
ssl_context = ssl._create_unverified_context()

urls = [
    ("raw_legislation/Rwanda/en/Law_regulating_labour_2018.pdf", "https://www.ilo.org/dyn/natlex/docs/ELECTRONIC/109391/135706/F-835698380/RWA109391%20Eng.pdf"),
    ("raw_legislation/Nigeria/en/CAMA_2020.pdf", "https://www.cac.gov.ng/wp-content/uploads/2020/12/CAMA-NOTE-BOOK-FULL-VERSION.pdf"),
    ("raw_legislation/Kenya/en/Companies_Act_2015.pdf", "https://kenyalaw.org/kl/fileadmin/pdfdownloads/Acts/CompaniesAct2015.pdf"),
]

for filepath, url in urls:
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    print(f"Fetching {url} -> {filepath}...")
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, context=ssl_context, timeout=30) as resp:
            data = resp.read()
            with open(filepath, "wb") as f:
                f.write(data)
        print(f"  [SUCCESS] {os.path.getsize(filepath) / 1024:.1f} KB downloaded.")
    except Exception as e:
        print(f"  [FAILED] {e}")

#!/usr/bin/env python3
"""
scrape_laws.py - Automated scraper to download legal PDF documents
for Kenya, Nigeria, and Rwanda into raw_legislation/ structure.
Uses curl.exe with insecure flag (-k) to bypass SSL certificate issues.
"""

import os
import subprocess
import urllib.request
import urllib.error

# Official / reliable PDF downloads for primary legislation
LEGISLATION_URLS = {
    "Kenya": {
        "en": [
            {
                "filename": "Employment_Act_2007.pdf",
                "url": "https://cotu-kenya.org/wp-content/uploads/2017/07/EMPLOYMENT_ACT_2007.pdf"
            },
            {
                "filename": "Companies_Act_2015.pdf",
                "url": "https://kenyalaw.org/kl/fileadmin/pdfdownloads/Acts/CompaniesAct2015.pdf"
            }
        ]
    },
    "Nigeria": {
        "en": [
            {
                "filename": "Labour_Act_2004.pdf",
                "url": "https://lawsofnigeria.placng.org/laws/L1.pdf"
            },
            {
                "filename": "CAMA_2020.pdf",
                "url": "https://www.cac.gov.ng/wp-content/uploads/2020/12/CAMA-NOTE-BOOK-FULL-VERSION.pdf"
            }
        ]
    },
    "Rwanda": {
        "en": [
            {
                "filename": "Law_regulating_labour_2018.pdf",
                "url": "https://www.ilo.org/dyn/natlex/docs/ELECTRONIC/109391/135706/F-835698380/RWA109391%20Eng.pdf"
            }
        ]
    }
}

def download_with_urllib(url, filepath):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            with open(filepath, 'wb') as out_file:
                out_file.write(response.read())
        return True
    except Exception as e:
        print(f"[urllib info] Failed: {e}")
        return False

def download_with_curl(url, filepath):
    print(f"[curl fallback] Downloading using curl.exe with SSL bypass...")
    cmd = [
        "curl.exe",
        "-k",      # Insecure - ignore SSL cert validation issues
        "-L",      # Follow redirects
        "-o", filepath,
        "-A", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        url
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(filepath) and os.path.getsize(filepath) > 10240:
            return True
        return False
    except Exception as e:
        print(f"[curl info] Failed: {e}")
        return False

def download_file(url, filepath):
    print(f"Downloading: {url} -> {filepath}")
    # Try urllib first
    if download_with_urllib(url, filepath):
        print(f"[SUCCESS] Downloaded via urllib. Size: {os.path.getsize(filepath) / 1024:.1f} KB")
        return True
    # Fallback to curl
    if download_with_curl(url, filepath):
        print(f"[SUCCESS] Downloaded via curl. Size: {os.path.getsize(filepath) / 1024:.1f} KB")
        return True
    
    print("[ERROR] All download attempts failed.")
    if os.path.exists(filepath) and os.path.getsize(filepath) < 1024:
        try:
            os.remove(filepath)
        except Exception:
            pass
    return False

def main():
    raw_dir = "raw_legislation"
    os.makedirs(raw_dir, exist_ok=True)
    
    print("=== Starting Legal Resource Scraping ===")
    
    success_count = 0
    total_count = 0
    
    for country, langs in LEGISLATION_URLS.items():
        for lang, docs in langs.items():
            dest_dir = os.path.join(raw_dir, country, lang)
            os.makedirs(dest_dir, exist_ok=True)
            
            for doc in docs:
                total_count += 1
                filepath = os.path.join(dest_dir, doc["filename"])
                
                if os.path.exists(filepath) and os.path.getsize(filepath) > 10240:
                    print(f"File already exists (cached): {filepath}")
                    success_count += 1
                    print("-" * 50)
                    continue
                
                # Download file
                if download_file(doc["url"], filepath):
                    success_count += 1
                print("-" * 50)
                
    print(f"=== Scraping complete: {success_count}/{total_count} documents downloaded successfully. ===")

if __name__ == "__main__":
    main()

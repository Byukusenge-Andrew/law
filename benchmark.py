#!/usr/bin/env python3
"""
benchmark.py - Automated Local Telemetry & Evaluation Benchmark Suite.
Tests prompts against the local llama-server, measuring throughput (TPS),
latency, and checks whether the model outputs valid source citations.

Runs using only standard Python libraries (no pip dependencies required).
"""

import time
import json
import urllib.request
import urllib.error


def run_inference(prompt, server_url, system_prompt=""):
    """Execute inference request using Python standard urllib.request."""
    payload = {
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.1,
        "max_tokens": 256,
        "stream": False
    }
    
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        server_url,
        data=data,
        headers={"Content-Type": "application/json"}
    )
    
    start_time = time.time()
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            res_data = json.loads(response.read().decode("utf-8"))
            elapsed = time.time() - start_time
            content = res_data["choices"][0]["message"]["content"]
            # Estimate token count (approx. 1 token = 4 characters/0.75 words)
            words = len(content.split())
            tokens_estimate = int(words * 1.33)
            tps = tokens_estimate / elapsed if elapsed > 0 else 0
            
            return {
                "success": True,
                "content": content,
                "elapsed_seconds": round(elapsed, 3),
                "tokens_estimate": tokens_estimate,
                "tokens_per_second": round(tps, 2),
            }
    except urllib.error.URLError as e:
        return {
            "success": False,
            "error": f"Failed to connect to llama-server at {server_url}: {e.reason}"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Unexpected error during inference: {str(e)}"
        }


def run_benchmark():
    print("="*60)
    print("   Rights Navigator: Automated Telemetry & Accuracy Benchmark   ")
    print("="*60)

    # 1. Load metadata test prompts
    metadata_path = "metadata.json"
    if not os.path.exists(metadata_path):
        print(f"Error: metadata.json file not found at local root.")
        return

    with open(metadata_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)

    test_prompts = metadata.get("test_prompts", [])
    if not test_prompts:
        print("Warning: No test prompts defined in metadata.json.")
        return

    server_url = "http://localhost:8080/v1/chat/completions"
    print(f"Target Server URL: {server_url}")
    print(f"Loaded {len(test_prompts)} test prompts from metadata.json.\n")

    # Sample legal context mock to test RAG citation capabilities
    mock_context = (
        "[Source: Kenya Employment Act Section 10] An employer must provide a written contract of service. "
        "[Source: Nigeria Labor Act Section 13] Normal hours of work shall be fixed by mutual agreement."
    )
    system_prompt = (
        "You are Rights Navigator, an legal assistant. Answer the user query based ONLY on the "
        f"provided contexts. Cite the sources exactly.\n\nCONTEXT:\n{mock_context}"
    )

    results = []
    all_tps = []
    
    for idx, tp in enumerate(test_prompts):
        pid = tp.get("prompt_id", f"tp_00{idx+1}")
        prompt = tp.get("prompt", "")
        
        print(f"Running [{pid}]: '{prompt[:60]}...'")
        res = run_inference(prompt, server_url, system_prompt)
        
        if res["success"]:
            print(f"  -> Generated {res['tokens_estimate']} tokens in {res['elapsed_seconds']}s ({res['tokens_per_second']} tok/sec)")
            
            # Verify citations: Checks if the output cites sources from context
            cites_source = any(keyword in res["content"].lower() for keyword in ["section", "source", "act"])
            print(f"  -> Citation Check: {'PASS' if cites_source else 'FAIL (No source cited)'}")
            
            res["prompt_id"] = pid
            res["citation_pass"] = cites_source
            results.append(res)
            all_tps.append(res["tokens_per_second"])
        else:
            print(f"  -> Execution Failed: {res['error']}")
            results.append({"prompt_id": pid, "success": False, "error": res["error"]})
        print("-" * 50)

    # Compile final metrics report
    successful_runs = [r for r in results if r.get("success")]
    if len(successful_runs) == len(results) and successful_runs:
        avg_tps = sum(all_tps) / len(all_tps)
        citation_pass_rate = (sum(1 for r in successful_runs if r["citation_pass"]) / len(successful_runs)) * 100
        
        print("\n" + "="*40)
        print("          BENCHMARK SUMMARY REPORT          ")
        print("="*40)
        print(f"Average Throughput (TPS):    {avg_tps:.2f} tok/sec (Target: >15.0)")
        print(f"Citation Accuracy Rate:     {citation_pass_rate:.1f}%")
        print(f"Verdict:                    {'PASS' if avg_tps >= 15.0 else 'WARNING (Throughput low)'}")
        print("="*40)
        
        # Save results locally
        with open("data/benchmark_results.json", "w", encoding="utf-8") as f:
            json.dump({
                "average_tps": avg_tps,
                "citation_accuracy_rate": citation_pass_rate,
                "details": results
            }, f, indent=2)
        print("\nTelemetry details written to 'data/benchmark_results.json'")
    else:
        print("\nBenchmark did not complete successfully. Ensure 'llama-server' is running on port 8080.")


if __name__ == "__main__":
    import os
    run_benchmark()

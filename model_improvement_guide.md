# Guide: How to Improve the Rights Navigator AI Model

This guide outlines actionable steps to improve the intelligence, accuracy, legal reasoning, and response formatting of the **Rights Navigator** AI model.

---

## 1. Dataset Expansion & Quality (Highest Impact)

The fine-tuned model's quality is directly bound to its training dataset (`data/train_data.jsonl`).

### A. Increase Q&A Diversity
* **Current state**: The dataset relies on a small set of seed examples and raw DB chunk extractions.
* **Improvement**:
  1. Add **500–1,000 high-quality Q&A pairs** covering specific legal scenarios (e.g. director liabilities, shareholder disputes, labor notice periods, minimum wage penalties).
  2. Include **Multi-Step Reasoning (Chain of Thought)** examples where the model cites the law first, analyzes the scenario, and then draws a clear legal conclusion.

### B. Format Consistency
Ensure all training data strictly uses the `tiny-aya` turn template:
```json
{
  "text": "<|START_OF_TURN_TOKEN|><|SYSTEM_TOKEN|>You are Rights Navigator, a comprehensive and expert offline legal compliance assistant for Africa...<|END_OF_TURN_TOKEN|><|START_OF_TURN_TOKEN|><|USER_TOKEN|>What are the requirements to register a private company in Rwanda?<|END_OF_TURN_TOKEN|><|START_OF_TURN_TOKEN|><|CHATBOT_TOKEN|>Under Article 7 of Law N° 007/2021..."
}
```

---

## 2. Fine-Tuning Optimizations (`fine_tune.py`)

### A. Tune LoRA Parameters
Increase the capacity of the LoRA adapters in `fine_tune.py`:
```python
LoraConfig(
    r=32,                  # Increased rank from 16 to 32
    lora_alpha=64,         # Alpha scaling
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    lora_dropout=0.05,
    bias="none",
    task_type="CAUSAL_LM",
)
```

### B. Training Hyperparameters
* Increase `num_train_epochs` from `1` to `3` or `4`.
* Use early stopping with `eval_strategy="epoch"` to pick the checkpoint with the lowest validation loss.
* Maintain `completion_only_loss=True` in `SFTConfig` so loss is only computed on the chatbot's answer, not the prompt.

---

## 3. Base Model Selection

If hardware allows, upgrading the base model improves instruction following and structured output generation:

| Base Model | Size | Strengths |
| :--- | :--- | :--- |
| **`CohereLabs/tiny-aya-earth`** | 1.6B–3.3B | Default; multilingual African support |
| **`Qwen/Qwen2.5-3B-Instruct`** | 3B | Outstanding reasoning, legal comprehension, and formatting |
| **`meta-llama/Llama-3.2-3B-Instruct`** | 3B | Excellent multi-turn instruction following |

---

## 4. Quantization & Export (`llama.cpp`)

After fine-tuning and merging weights:
1. Merge the LoRA adapter with the base model:
   ```bash
   python -c "from peft import PeftModel; from transformers import AutoModelForCausalLM, AutoTokenizer; base = AutoModelForCausalLM.from_pretrained('CohereLabs/tiny-aya-earth'); merged = PeftModel.from_pretrained(base, './output/rights_navigator_adapter').merge_and_unload(); merged.save_pretrained('./output/merged_model'); AutoTokenizer.from_pretrained('CohereLabs/tiny-aya-earth').save_pretrained('./output/merged_model')"
   ```
2. Convert to GGUF using `Q4_K_M` or `Q5_K_M` (5-bit quantization provides noticeable accuracy gains over 4-bit with minimal extra RAM):
   ```bash
   python llama.cpp/convert_hf_to_gguf.py ./output/merged_model --outfile model/rights-navigator-q4_k_m.gguf
   ```

---

## Summary Checklist
- [ ] Add 500+ curated Q&A pairs to `data/train_data.jsonl` using `update_corpus.py`.
- [ ] Increase LoRA rank (`r=32`) and epochs (`epochs=3`) in `fine_tune.py`.
- [ ] Run QLoRA training on GPU (`python fine_tune.py`).
- [ ] Merge and quantize model to `GGUF Q4_K_M` or `Q5_K_M`.
- [ ] Deploy new GGUF file to `model/rights-navigator-q4_k_m.gguf`.

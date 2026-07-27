import os
import argparse
import torch
from dotenv import load_dotenv
from datasets import load_dataset
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    EarlyStoppingCallback,
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from trl import SFTConfig, SFTTrainer

# Load .env from project root (silently ignored if file doesn't exist)
load_dotenv()


def parse_args():
    parser = argparse.ArgumentParser(description="Fine-tune tiny-aya-earth with QLoRA SFT.")
    # Env vars are the defaults; CLI args override them
    parser.add_argument("--base_model",  type=str,
                        default=os.environ.get("BASE_MODEL", "CohereLabs/tiny-aya-earth"))
    parser.add_argument("--data_path",   type=str,
                        default=os.environ.get("DATA_PATH", "data/train_data.jsonl"))
    parser.add_argument("--output_dir",  type=str,
                        default=os.environ.get("OUTPUT_DIR", "./output/rights_navigator_adapter"))
    parser.add_argument("--epochs",      type=int,   default=3)
    parser.add_argument("--batch_size",  type=int,   default=2)
    parser.add_argument("--lr",          type=float, default=2e-4)
    return parser.parse_args()


RESPONSE_TEMPLATE = "<|START_OF_TURN_TOKEN|><|CHATBOT_TOKEN|>"


def split_prompt_completion(example):
    """Split a 'text' field into prompt/completion at the chatbot response marker."""
    text = example["text"]
    idx = text.find(RESPONSE_TEMPLATE)
    if idx == -1:
        return {"prompt": text, "completion": ""}
    split_at = idx + len(RESPONSE_TEMPLATE)
    return {"prompt": text[:split_at], "completion": text[split_at:]}


def main():
    args = parse_args()

    # HuggingFace authentication — reads from .env / environment
    hf_token = os.environ.get("HF_TOKEN")
    if hf_token and hf_token != "hf_replace_with_your_token":
        from huggingface_hub import login
        login(token=hf_token)
        print("✓ HuggingFace login successful (token from .env).")
    else:
        raise EnvironmentError(
            "HF_TOKEN not set or still has placeholder value.\n"
            "Edit .env and set: HF_TOKEN=hf_your_real_token\n"
            "Get a token at: https://huggingface.co/settings/tokens\n"
            "Accept the licence: https://huggingface.co/CohereLabs/tiny-aya-earth"
        )

    print(f"\n{'='*55}")
    print(f" Rights Navigator — QLoRA Fine-Tuning Pipeline")
    print(f"{'='*55}")
    print(f" Base model : {args.base_model}")
    print(f" Dataset    : {args.data_path}")
    print(f" Output     : {args.output_dir}")
    print(f" Device     : {'CUDA' if torch.cuda.is_available() else 'CPU (slow!)'}")
    print(f"{'='*55}\n")

    # 1. Quantization Config
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_use_double_quant=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16,
    )

    # 2. Tokenizer
    print("Loading tokenizer...")
    tok = AutoTokenizer.from_pretrained(args.base_model, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    tok.padding_side = "right"

    # 3. Base model in 4-bit
    print("Loading base model in 4-bit quantization...")
    model = AutoModelForCausalLM.from_pretrained(
        args.base_model,
        quantization_config=bnb_config,
        device_map="auto",
        trust_remote_code=True,
    )
    model = prepare_model_for_kbit_training(model)

    # 4. LoRA adapters
    print("Attaching LoRA adapters...")
    model = get_peft_model(model, LoraConfig(
        r=32, lora_alpha=64,
        target_modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"],
        lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
    ))
    model.print_trainable_parameters()

    # 5. Dataset — split "text" field into prompt/completion at response marker
    print(f"Loading and splitting dataset from {args.data_path}...")
    raw_ds = load_dataset("json", data_files=args.data_path, split="train")
    raw_ds = raw_ds.map(split_prompt_completion, remove_columns=raw_ds.column_names)
    ds = raw_ds.train_test_split(test_size=0.1, seed=42)
    print(f"  Train: {len(ds['train'])} examples | Val: {len(ds['test'])} examples")

    # 6. Training config (modern SFTConfig API)
    model.config.use_cache = False

    sft_config = SFTConfig(
        output_dir=args.output_dir,
        max_length=512,
        completion_only_loss=True,       # Masks prompt tokens from loss — replaces old DataCollator
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        gradient_accumulation_steps=2,
        optim="paged_adamw_8bit",
        logging_steps=5,
        learning_rate=args.lr,
        fp16=not torch.cuda.is_bf16_supported(),
        bf16=torch.cuda.is_bf16_supported(),
        max_grad_norm=0.3,
        warmup_ratio=0.03,
        lr_scheduler_type="cosine",
        weight_decay=0.01,
        gradient_checkpointing=True,
        eval_strategy="epoch",
        save_strategy="epoch",
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        load_best_model_at_end=True,
        report_to="none",
    )

    trainer = SFTTrainer(
        model=model,
        train_dataset=ds["train"],
        eval_dataset=ds["test"],
        args=sft_config,
        processing_class=tok,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=1)],
    )

    # 7. Train
    print("\nLaunching training loop...\n")
    trainer.train()
    trainer.model.save_pretrained(args.output_dir)
    tok.save_pretrained(args.output_dir)
    print(f"\n✓ Adapter saved to: {args.output_dir}")

    print("\n" + "="*55)
    print(" NEXT: Merge weights and convert to GGUF")
    print("="*55)
    print("  See merge_convert_quantize.py for the full pipeline. Summary:")
    print("")
    print("  1. Merge LoRA adapter into base model (use dtype=, not torch_dtype=):")
    print(f"     base = AutoModelForCausalLM.from_pretrained('{args.base_model}',")
    print("                dtype=torch.float16, device_map={'': 'cuda'},")
    print("                trust_remote_code=True, low_cpu_mem_usage=True)")
    print(f"     merged = PeftModel.from_pretrained(base, '{args.output_dir}').merge_and_unload()")
    print("     merged.save_pretrained('./output/merged_model', max_shard_size='1GB')")
    print("")
    print("  2. Patch llama.cpp's tokenizer recognition BEFORE converting —")
    print("     Tiny Aya's tokenizer hash isn't registered upstream yet.")
    print("     conversion/base.py needs a 'command-r' pre-tokenizer mapping")
    print("     added for chkhsh 89377a9f52591931c0fe65a2096be15bb578e5f211dc1dc2298a92dbede010bb")
    print("     (see merge_convert_quantize.py's patch step — auto-detects indentation).")
    print("")
    print("  3. Convert to GGUF (f16 intermediate, NOT yet quantized):")
    print("     python llama.cpp/convert_hf_to_gguf.py ./output/merged_model \\")
    print("            --outfile rights-navigator-f16.gguf --outtype f16")
    print("")
    print("  4. Quantize to Q4_K_M (requires llama-quantize binary — build with cmake):")
    print("     ./llama.cpp/build/bin/llama-quantize \\")
    print("            rights-navigator-f16.gguf model/rights-navigator-q4_k_m.gguf Q4_K_M")
    print("="*55 + "\n")


if __name__ == "__main__":
    main()
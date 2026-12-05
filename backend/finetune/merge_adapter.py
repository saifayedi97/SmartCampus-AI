"""Merge the LoRA adapter into the base model (fp16) so it can be served by vLLM or converted to GGUF for Ollama.

    python -m finetune.merge_adapter --base Qwen/Qwen2.5-1.5B-Instruct --adapter finetune/out/smartcampus-tn-lora
"""

import argparse

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="Qwen/Qwen2.5-1.5B-Instruct")
    p.add_argument("--adapter", default="finetune/out/smartcampus-tn-lora")
    p.add_argument("--out", default="finetune/out/smartcampus-tn-merged")
    args = p.parse_args()
    base = AutoModelForCausalLM.from_pretrained(args.base, torch_dtype=torch.float16)
    model = PeftModel.from_pretrained(base, args.adapter).merge_and_unload()
    model.save_pretrained(args.out, safe_serialization=True)
    AutoTokenizer.from_pretrained(args.adapter).save_pretrained(args.out)
    print(f"Merged model saved to {args.out}")


if __name__ == "__main__":
    main()

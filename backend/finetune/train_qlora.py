"""QLoRA fine-tuning of an open-source instruct model for Tunisian / Arabizi understanding.

    pip install -r requirements-finetune.txt
    python -m finetune.build_dataset --n 3000
    python -m finetune.train_qlora --base Qwen/Qwen2.5-1.5B-Instruct --epochs 3

Defaults fit a single 8-16 GB GPU (or a free Colab T4) thanks to 4-bit quantisation.
"""

import argparse

import torch
from datasets import load_dataset
from peft import LoraConfig, prepare_model_for_kbit_training
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from trl import SFTConfig, SFTTrainer


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="Qwen/Qwen2.5-1.5B-Instruct")
    p.add_argument("--train", default="finetune/data/train.jsonl")
    p.add_argument("--valid", default="finetune/data/valid.jsonl")
    p.add_argument("--out", default="finetune/out/smartcampus-tn-lora")
    p.add_argument("--epochs", type=float, default=3)
    p.add_argument("--lr", type=float, default=2e-4)
    p.add_argument("--rank", type=int, default=16)
    p.add_argument("--batch", type=int, default=4)
    p.add_argument("--grad-accum", type=int, default=4)
    p.add_argument("--max-len", type=int, default=1024)
    p.add_argument("--no-4bit", action="store_true", help="plain LoRA (bf16) instead of QLoRA")
    args = p.parse_args()

    tokenizer = AutoTokenizer.from_pretrained(args.base)
    tokenizer.pad_token = tokenizer.pad_token or tokenizer.eos_token
    quant = None if args.no_4bit else BitsAndBytesConfig(
        load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True,
    )
    model = AutoModelForCausalLM.from_pretrained(args.base, quantization_config=quant, torch_dtype=torch.bfloat16, device_map="auto")
    if quant:
        model = prepare_model_for_kbit_training(model)

    lora = LoraConfig(
        r=args.rank, lora_alpha=args.rank * 2, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    )
    data = load_dataset("json", data_files={"train": args.train, "validation": args.valid})
    config = SFTConfig(
        output_dir=args.out, num_train_epochs=args.epochs, learning_rate=args.lr, per_device_train_batch_size=args.batch,
        gradient_accumulation_steps=args.grad_accum, lr_scheduler_type="cosine", warmup_ratio=0.03, logging_steps=20,
        eval_strategy="epoch", save_strategy="epoch", bf16=True, max_length=args.max_len,
        assistant_only_loss=False, report_to="none",
    )
    trainer = SFTTrainer(model=model, args=config, train_dataset=data["train"], eval_dataset=data["validation"],
                         processing_class=tokenizer, peft_config=lora)
    trainer.train()
    trainer.save_model(args.out)
    tokenizer.save_pretrained(args.out)
    print(f"LoRA adapter saved to {args.out}")


if __name__ == "__main__":
    main()

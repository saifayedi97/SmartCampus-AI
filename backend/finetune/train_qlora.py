"""QLoRA fine-tuning of an open-source instruct model for Tunisian / Arabizi understanding.

    pip install -r requirements-finetune.txt
    python -m finetune.build_dataset --n 3000
    python -m finetune.train_qlora                       # Colab T4 / GPU >= 8 GB
    python -m finetune.train_qlora --preset 4gb          # GTX 1650 Ti and other 4 GB cards
Re-running the same command resumes from the last epoch checkpoint saved in --out.

Choices
  * 4-bit NF4 base + LoRA r=16 on every attention/MLP projection (QLoRA).
  * The loss is computed on the assistant answer only (prompt/completion format), not on the
    long system prompt that is identical in every NLU example.
  * bf16 on GPUs with native support (Ampere+), fp16 otherwise (T4, GTX 16xx: bf16 would only be emulated).
"""

import argparse
import math
import os
from collections import Counter

import torch
from datasets import load_dataset
from peft import LoraConfig, prepare_model_for_kbit_training
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from transformers.trainer_utils import get_last_checkpoint
from trl import SFTConfig, SFTTrainer

PRESETS = {
    # per-device batch, gradient accumulation (effective batch 16 in both cases)
    "default": {"batch": 4, "grad_accum": 4},
    "4gb": {"batch": 1, "grad_accum": 16},
}


def fix_dtypes(model, fp16: bool) -> None:
    """fp16 mixed precision needs fp32 trainable weights (the GradScaler cannot unscale fp16/bf16 gradients).
    Depending on library versions, LoRA weights or non-quantised layers can come out in bf16, which also is
    only *emulated* (slow) on T4 / GTX 16xx GPUs: normalise everything here, whatever the versions."""
    before = Counter((str(p.dtype).removeprefix("torch."), p.requires_grad) for p in model.parameters())
    for param in model.parameters():
        if param.requires_grad and param.dtype != torch.float32:
            param.data = param.data.float()
        elif fp16 and not param.requires_grad and param.dtype == torch.bfloat16:
            param.data = param.data.to(torch.float16)
    after = Counter((str(p.dtype).removeprefix("torch."), p.requires_grad) for p in model.parameters())
    print("dtypes (dtype, trainable) -> tensors | before:", dict(before), "| after:", dict(after))


def to_prompt_completion(example: dict) -> dict:
    messages = example["messages"]
    return {"prompt": messages[:-1], "completion": messages[-1:]}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="Qwen/Qwen2.5-1.5B-Instruct")
    p.add_argument("--train", default="finetune/data/train.jsonl")
    p.add_argument("--valid", default="finetune/data/valid.jsonl")
    p.add_argument("--out", default="finetune/out/smartcampus-tn-lora")
    p.add_argument("--preset", choices=list(PRESETS), default="default")
    p.add_argument("--epochs", type=float, default=2)
    p.add_argument("--lr", type=float, default=2e-4)
    p.add_argument("--rank", type=int, default=16)
    p.add_argument("--batch", type=int)
    p.add_argument("--grad-accum", type=int)
    p.add_argument("--max-len", type=int, default=1024)
    p.add_argument("--max-steps", type=int, default=-1, help="stop early (smoke tests)")
    p.add_argument("--no-4bit", action="store_true", help="plain LoRA instead of QLoRA (no bitsandbytes)")
    args = p.parse_args()
    preset = PRESETS[args.preset]
    batch = args.batch or preset["batch"]
    grad_accum = args.grad_accum or preset["grad_accum"]

    cuda = torch.cuda.is_available()
    # Native bf16 needs compute capability >= 8 (Ampere+). Recent PyTorch reports True on a T4 / GTX 16xx
    # (sm_75) because bf16 is *emulated* there, which is very slow: use fp16 on those cards.
    bf16 = cuda and torch.cuda.get_device_capability(0)[0] >= 8
    fp16 = cuda and not bf16
    dtype = torch.bfloat16 if bf16 else (torch.float16 if fp16 else torch.float32)
    if cuda:
        props = torch.cuda.get_device_properties(0)
        print(f"GPU: {props.name} (sm_{props.major}{props.minor}), {props.total_memory / 2**30:.1f} GiB, "
              f"precision={'bf16' if bf16 else 'fp16'}")
    else:
        print("No GPU found: CPU run (only useful for smoke tests).")

    tokenizer = AutoTokenizer.from_pretrained(args.base)
    tokenizer.pad_token = tokenizer.pad_token or tokenizer.eos_token
    use_4bit = cuda and not args.no_4bit
    quant = BitsAndBytesConfig(
        load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=dtype, bnb_4bit_use_double_quant=True,
    ) if use_4bit else None
    model = AutoModelForCausalLM.from_pretrained(
        args.base, quantization_config=quant, torch_dtype=dtype, device_map="auto" if cuda else None,
    )
    if use_4bit:
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)

    lora = LoraConfig(
        r=args.rank, lora_alpha=args.rank * 2, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    )
    data = load_dataset("json", data_files={"train": args.train, "validation": args.valid})
    data = data.map(to_prompt_completion, remove_columns=["messages"])

    steps_per_epoch = math.ceil(len(data["train"]) / (batch * grad_accum))
    total_steps = args.max_steps if args.max_steps > 0 else int(steps_per_epoch * args.epochs)
    config = SFTConfig(
        output_dir=args.out, num_train_epochs=args.epochs, max_steps=args.max_steps, learning_rate=args.lr,
        per_device_train_batch_size=batch, per_device_eval_batch_size=batch, gradient_accumulation_steps=grad_accum,
        gradient_checkpointing=True, lr_scheduler_type="cosine", warmup_steps=max(1, int(0.03 * total_steps)), logging_steps=10,
        eval_strategy="epoch" if args.max_steps < 0 else "no", save_strategy="epoch" if args.max_steps < 0 else "no",
        save_total_limit=1, bf16=bf16, fp16=fp16, max_length=args.max_len, completion_only_loss=True,
        optim="paged_adamw_8bit" if use_4bit else "adamw_torch", report_to="none", use_cpu=not cuda,
    )
    trainer = SFTTrainer(model=model, args=config, train_dataset=data["train"], eval_dataset=data["validation"],
                         processing_class=tokenizer, peft_config=lora)
    fix_dtypes(trainer.model, fp16)
    trainer.model.print_trainable_parameters()
    # Resume after a lost session (Colab recycles machines): checkpoints are saved at each epoch in --out.
    last = get_last_checkpoint(args.out) if os.path.isdir(args.out) else None
    if last:
        print(f"Reprise depuis {last}")
    trainer.train(resume_from_checkpoint=last)
    if args.max_steps < 0:
        print("Validation:", trainer.evaluate())
    trainer.save_model(args.out)
    tokenizer.save_pretrained(args.out)
    print(f"LoRA adapter saved to {args.out}")


if __name__ == "__main__":
    main()

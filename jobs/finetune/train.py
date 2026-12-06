"""Train on assigned idea splits and export a merged LoRA checkpoint."""

import argparse
import json
from importlib import import_module
from pathlib import Path

from jobs.finetune.data import check, read, reserved

MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
SETTINGS = {
    "rank": 16, "alpha": 32, "learning_rate": 0.0002, "epochs": 3,
    "batch_size": 1, "accumulation_steps": 8, "max_length": 3072, "seed": 4032,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--verdict-labels", required=True, type=Path)
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--revision", required=True, help="Exact upstream model commit SHA")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    rows = read(args.dataset)
    counts = check(rows, reserved(args.verdict_labels))
    torch = import_module("torch")
    peft = import_module("peft")
    hf = import_module("transformers")
    datasets = import_module("datasets")
    if not torch.cuda.is_available():
        raise SystemExit("A CUDA GPU is required for the configured training run")
    use_bfloat = torch.cuda.is_bf16_supported()
    dtype = torch.bfloat16 if use_bfloat else torch.float16
    tokenizer = hf.AutoTokenizer.from_pretrained(args.model, revision=args.revision)

    def encode(row):
        messages = [entry.model_dump() for entry in row.messages]
        prompt = tokenizer.apply_chat_template(messages[:-1], tokenize=True, add_generation_prompt=True)
        if hasattr(prompt, "input_ids"):
            prompt = prompt["input_ids"]
        full = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=False)
        if hasattr(full, "input_ids"):
            full = full["input_ids"]
        if full[:len(prompt)] != prompt or not len(prompt) < len(full) <= SETTINGS["max_length"]:
            raise ValueError(f"Invalid tokenized prompt boundary or max length for {row.id}")
        return {
            "input_ids": full, "attention_mask": [1] * len(full),
            "labels": [-100] * len(prompt) + full[len(prompt):],
        }

    training = datasets.Dataset.from_list([encode(row) for row in rows if row.split == "train"])
    validation = datasets.Dataset.from_list([encode(row) for row in rows if row.split == "validation"])
    backbone = hf.AutoModelForCausalLM.from_pretrained(
        args.model, revision=args.revision, torch_dtype=dtype, use_safetensors=True,
    )
    backbone.config.use_cache = False
    model = peft.get_peft_model(backbone, peft.LoraConfig(
        task_type="CAUSAL_LM", r=SETTINGS["rank"], lora_alpha=SETTINGS["alpha"],
        lora_dropout=0.05, bias="none", target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
    ))
    model.enable_input_require_grads()
    trainer = hf.Trainer(
        model=model, train_dataset=training, eval_dataset=validation, processing_class=tokenizer,
        data_collator=hf.DataCollatorForSeq2Seq(tokenizer=tokenizer, label_pad_token_id=-100),
        args=hf.TrainingArguments(
            output_dir=str(args.output / "checkpoints"), num_train_epochs=SETTINGS["epochs"],
            per_device_train_batch_size=SETTINGS["batch_size"], per_device_eval_batch_size=SETTINGS["batch_size"],
            gradient_accumulation_steps=SETTINGS["accumulation_steps"], learning_rate=SETTINGS["learning_rate"],
            eval_strategy="epoch", save_strategy="epoch", load_best_model_at_end=True, logging_steps=5,
            save_total_limit=2, seed=SETTINGS["seed"], report_to=[], gradient_checkpointing=True,
            bf16=use_bfloat, fp16=not use_bfloat,
        ),
    )
    trainer.train()
    measurements = trainer.evaluate()
    trainer.save_model(str(args.output / "adapter"))
    merged = trainer.model.merge_and_unload()
    merged.config.use_cache = True
    merged.save_pretrained(args.output / "merged", safe_serialization=True)
    tokenizer.save_pretrained(args.output / "merged")
    (args.output / "training.json").write_text(json.dumps({
        "base": args.model, "base_revision": args.revision, "settings": SETTINGS, "data": counts,
        "evaluations": measurements, "history": trainer.state.log_history,
    }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

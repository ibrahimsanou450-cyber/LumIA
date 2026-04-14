"""
lumia/training/fine_tuner.py
Fine-tuning du modèle LLM sur les données solaires LumIA.
SANOU Ibrahim — 2iE 2026

Supporte : HuggingFace Transformers + PEFT/LoRA + Unsloth
"""
import logging
import json
from pathlib import Path
from typing import Optional, Dict

logger = logging.getLogger("LumIA.FineTuner")

BASE_MODEL = "mistralai/Mistral-7B-Instruct-v0.2"


class FineTuner:
    """
    Orchestre le fine-tuning du LLM de base sur les données solaires LumIA.
    
    PRÉREQUIS MATÉRIELS :
    - GPU NVIDIA avec ≥ 16 Go VRAM (ex: RTX 3090, A100)
    - OU Google Colab Pro / Kaggle (GPU T4 gratuit suffisant avec quantisation 4-bit)
    - RAM : 16 Go minimum
    
    INSTALLATION :
        pip install transformers datasets peft trl accelerate bitsandbytes
        pip install unsloth[colab]   # Pour Google Colab (plus rapide)
    """

    def __init__(self, data_dir: str = "lumia/data", output_dir: str = "models"):
        self.data_dir   = Path(data_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def lancer_finetuning(
        self,
        modele_base: str = BASE_MODEL,
        train_file: str = "train.jsonl",
        val_file: str = "val.jsonl",
        nb_epochs: int = 3,
        batch_size: int = 4,
        lr: float = 2e-4,
        max_length: int = 2048,
        output_name: str = "lumia_llm_ft",
    ) -> str:
        """
        Lance le fine-tuning complet avec LoRA + QLoRA 4-bit.
        
        Paramètres recommandés :
        - nb_epochs = 3-5 (commencer par 3)
        - batch_size = 4 (augmenter si assez de VRAM)
        - lr = 2e-4 (learning rate LoRA)
        - max_length = 2048 tokens
        """
        try:
            import torch
            from datasets import Dataset
            from transformers import (
                AutoTokenizer, AutoModelForCausalLM,
                TrainingArguments, BitsAndBytesConfig
            )
            from peft import LoraConfig, get_peft_model, TaskType
            from trl import SFTTrainer
        except ImportError as e:
            raise ImportError(
                f"Bibliothèques manquantes : {e}\n"
                "Installez : pip install transformers datasets peft trl accelerate bitsandbytes"
            )

        logger.info(f"Fine-tuning : {modele_base} → {output_name}")
        logger.info(f"Epochs: {nb_epochs} | Batch: {batch_size} | LR: {lr}")

        # ── 1. Charger les données ─────────────────────────────
        def charger_jsonl(path: str):
            data = []
            with open(path, encoding="utf-8") as f:
                for ligne in f:
                    data.append(json.loads(ligne.strip()))
            return data

        train_data = charger_jsonl(str(self.data_dir / train_file))
        val_data   = charger_jsonl(str(self.data_dir / val_file))

        # Formater pour SFTTrainer
        def formater(exemple):
            msgs = exemple["messages"]
            system = next((m["content"] for m in msgs if m["role"]=="system"),"")
            user   = next((m["content"] for m in msgs if m["role"]=="user"),"")
            asst   = next((m["content"] for m in msgs if m["role"]=="assistant"),"")
            return {"text": f"<s>[INST] {system}\n\n{user} [/INST] {asst} </s>"}

        train_ds = Dataset.from_list([formater(e) for e in train_data])
        val_ds   = Dataset.from_list([formater(e) for e in val_data])
        logger.info(f"Dataset : {len(train_ds)} train | {len(val_ds)} val")

        # ── 2. Configuration quantisation 4-bit (QLoRA) ────────
        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,
        )

        # ── 3. Charger le modèle de base ───────────────────────
        logger.info("Chargement du modèle de base...")
        tokenizer = AutoTokenizer.from_pretrained(modele_base, trust_remote_code=True)
        tokenizer.pad_token = tokenizer.eos_token

        modele = AutoModelForCausalLM.from_pretrained(
            modele_base,
            quantization_config=bnb_config,
            device_map="auto",
            trust_remote_code=True,
        )
        modele.config.use_cache = False

        # ── 4. Configuration LoRA ──────────────────────────────
        lora_config = LoraConfig(
            r=64,                    # Rang LoRA (64 = bon équilibre)
            lora_alpha=16,           # Alpha LoRA
            lora_dropout=0.05,       # Dropout régularisation
            target_modules=["q_proj","k_proj","v_proj","o_proj",
                             "gate_proj","up_proj","down_proj"],
            bias="none",
            task_type=TaskType.CAUSAL_LM,
        )
        modele = get_peft_model(modele, lora_config)
        modele.print_trainable_parameters()

        # ── 5. Configuration entraînement ─────────────────────
        output_path = str(self.output_dir / output_name)
        args = TrainingArguments(
            output_dir=output_path,
            num_train_epochs=nb_epochs,
            per_device_train_batch_size=batch_size,
            gradient_accumulation_steps=4,
            learning_rate=lr,
            lr_scheduler_type="cosine",
            warmup_ratio=0.05,
            fp16=True,
            logging_steps=25,
            evaluation_strategy="steps",
            eval_steps=100,
            save_strategy="steps",
            save_steps=200,
            load_best_model_at_end=True,
            report_to="none",
            dataloader_num_workers=2,
            group_by_length=True,
        )

        # ── 6. Lancer l'entraînement ──────────────────────────
        trainer = SFTTrainer(
            model=modele,
            args=args,
            train_dataset=train_ds,
            eval_dataset=val_ds,
            tokenizer=tokenizer,
            dataset_text_field="text",
            max_seq_length=max_length,
        )

        logger.info("Démarrage de l'entraînement...")
        trainer.train()

        # ── 7. Sauvegarder le modèle final ────────────────────
        trainer.save_model(output_path)
        tokenizer.save_pretrained(output_path)
        logger.info(f"✓ Modèle fine-tuné sauvegardé : {output_path}")
        return output_path

    def evaluer(self, modele_path: str, test_file: str = "test.jsonl") -> Dict:
        """Évalue le modèle sur le set de test."""
        try:
            from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
        except ImportError:
            raise ImportError("pip install transformers")

        tokenizer = AutoTokenizer.from_pretrained(modele_path)
        modele    = AutoModelForCausalLM.from_pretrained(modele_path)
        pipe      = pipeline("text-generation", model=modele,
                             tokenizer=tokenizer, max_new_tokens=256)

        exemples = []
        with open(str(self.data_dir / test_file)) as f:
            for ligne in f:
                exemples.append(json.loads(ligne))

        # Évaluation sur 20 exemples
        n_test = min(20, len(exemples))
        correct = 0
        for ex in exemples[:n_test]:
            msgs   = ex["messages"]
            prompt = f"[INST] {msgs[-2]['content']} [/INST]"
            ref    = msgs[-1]["content"]
            gen    = pipe(prompt)[0]["generated_text"]
            # Critère simple : les mots clés numériques du résultat attendu sont dans la réponse
            mots_cles = [w for w in ref.split() if w.replace(",","").replace(".","").isdigit()]
            if any(m in gen for m in mots_cles[:3]):
                correct += 1

        score = correct / n_test if n_test > 0 else 0
        logger.info(f"Score évaluation : {score:.1%} ({correct}/{n_test})")
        return {"score": score, "n_test": n_test, "correct": correct}

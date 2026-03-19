"""
Train Model — SentenceTransformer Fine-Tuning Utility
=====================================================
Fine-tunes the base semantic model (all-MiniLM-L6-v2) on labelled 
compliance transcripts to improve zero-shot accuracy over time.

Usage:
    python scripts/train_model.py
"""

import os
import json
import logging
import argparse

logger = logging.getLogger("TrainModel")

try:
    from sentence_transformers import SentenceTransformer, InputExample, losses
    from torch.utils.data import DataLoader
    SENTENCE_TF_AVAILABLE = True
except ImportError:
    SENTENCE_TF_AVAILABLE = False


def load_training_data(filepath: str) -> list:
    """
    Mock implementation: Reads JSON pairs of text -> violation category 
    and packages them as `InputExample` objects for contrastive learning.
    """
    if not os.path.exists(filepath):
        logger.warning(f"No training data found at {filepath}, using mock data.")
        return [
            InputExample(texts=["this is completely risk free", "guaranteed returns"], label=0.9),
            InputExample(texts=["deposit today or lose this offer", "pressure selling"], label=0.88),
            InputExample(texts=["i am earning commission", "conflict of interest"], label=0.95),
            InputExample(texts=["withdrawal takes too long", "withdrawal obstruction"], label=0.9)
        ]

    # If file exists, load it
    examples = []
    with open(filepath, "r") as f:
        data = json.load(f)
        for item in data:
            examples.append(InputExample(
                texts=[item["text_a"], item["text_b"]], 
                label=float(item["similarity"])
            ))
    return examples


def train(data_path: str, output_path: str, epochs: int = 3, batch_size: int = 16):
    """Fine-tune the underlying ML model."""
    if not SENTENCE_TF_AVAILABLE:
        print("ERROR: sentence-transformers is not installed.")
        print("Please run: pip install sentence-transformers torch")
        return

    print("Initializing base model: all-MiniLM-L6-v2...")
    model = SentenceTransformer("all-MiniLM-L6-v2")

    print(f"Loading training data from: {data_path}")
    train_examples = load_training_data(data_path)
    train_dataloader = DataLoader(train_examples, shuffle=True, batch_size=batch_size)
    
    # CosineSimilarityLoss is standard for SentenceTransformers text pairs
    train_loss = losses.CosineSimilarityLoss(model=model)

    print(f"Beginning fine-tuning ({epochs} epochs)...")
    model.fit(
        train_objectives=[(train_dataloader, train_loss)],
        epochs=epochs,
        warmup_steps=100,
        output_path=output_path,
        show_progress_bar=True
    )
    
    print(f"Training complete. Fine-tuned model saved to: {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fine-tune the Compliance FlagModel")
    parser.add_argument("--data", type=str, default="data/training_pairs.json", help="Path to JSON training data")
    parser.add_argument("--output", type=str, default="models/compliance-minilm-v1", help="Path to save the fine-tuned model")
    parser.add_argument("--epochs", type=int, default=3, help="Number of training epochs")
    
    args = parser.parse_args()
    
    # Ensure directories exist
    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    os.makedirs(os.path.dirname(args.data), exist_ok=True)
    
    train(args.data, args.output, args.epochs)

"""Optional zero-shot classification. Similarity scores are not calibrated probabilities."""
from PIL import Image
import json
import sys

GROUPS = {
    "subjects": ["a rose or flower", "a bird", "an anatomical heart", "a gothic building", "a human figure", "a landscape", "abstract shapes", "other subject"],
    "styles": ["gothic illustration", "dark academia artwork", "botanical illustration", "minimalist artwork", "surrealist artwork", "vintage engraving", "abstract artwork", "other artistic style"],
}

def classify(path, model_path):
    import torch
    from transformers import CLIPModel, CLIPProcessor
    processor = CLIPProcessor.from_pretrained(model_path, local_files_only=True)
    model = CLIPModel.from_pretrained(model_path, local_files_only=True).eval()
    with Image.open(path) as source:
        if source.width * source.height > 40_000_000:
            raise ValueError("Image exceeds pixel limit")
        image = source.convert("RGB")
    result = {}
    with torch.inference_mode():
        for group, labels in GROUPS.items():
            inputs = processor(text=["An artwork depicting " + label for label in labels], images=image, return_tensors="pt", padding=True)
            logits = model(**inputs).logits_per_image[0].tolist()
            ranked = sorted(zip(labels, logits), key=lambda pair: pair[1], reverse=True)
            result[group] = [{"label": label, "relative_logit": round(score, 4)} for label, score in ranked[:3]]
    return {"candidates": result, "status": "pending_review", "publish_allowed": False,
            "score_type": "relative_model_logit", "model": "local CLIP"}

if __name__ == "__main__":
    print(json.dumps(classify(sys.argv[1], sys.argv[2]), ensure_ascii=False, indent=2))

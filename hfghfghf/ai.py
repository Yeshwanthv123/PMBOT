from transformers import pipeline
import torch

# Step 1: Load the model pipeline
pipe = pipeline("text-generation", model="HuggingFaceH4/zephyr-7b-beta",
                torch_dtype=torch.float16, device_map="auto")

# Step 2: Read questions from your Markdown file
with open("product_questions.md", "r", encoding="utf-8") as f:
    lines = f.readlines()

# Step 3: Extract only the questions (skip empty or markdown lines)
questions = [line.strip() for line in lines if line.strip() and not line.startswith("#")]

# Step 4: Loop through each question and classify
for q in questions:
    prompt = f"""
Classify the following interview question into difficulty (Easy/Medium/Hard)
and category (Behavioral/Strategy/Technical):
Question: {q}
Format: [Question] - [Difficulty] - [Category]
"""
    print(f"\n🔍 Input: {q}")
    try:
        result = pipe(prompt, max_new_tokens=100)[0]["generated_text"]
        print("🧠 Output:", result.strip())
    except Exception as e:
        print("⚠️ Error:", e)

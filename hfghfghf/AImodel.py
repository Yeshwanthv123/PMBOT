import google.generativeai as genai
import json
import re
import pandas as pd
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, text
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.sql import func
from sqlalchemy.exc import SQLAlchemyError
from sentence_transformers import SentenceTransformer, util
from urllib.parse import quote_plus
password = "Yeshwanth1@"
DB_URL = f"postgresql+psycopg2://postgres:{quote_plus(password)}@localhost:5432/questions"
genai.configure(api_key="AIzaSyBx8RZnKJ8HhMwYb0yx-bUr_1mvZBGBt04")
scraped_file_path = r"D:\webscrappper\scraped_page.md"
output_excel_path = r"D:\webscrappper\classified_questions.xlsx"

# --- SQLAlchemy Table Definition ---
Base = declarative_base()


class InterviewQuestion(Base):
    __tablename__ = 'interview_questions'
    id = Column(Integer, primary_key=True, autoincrement=True)
    question = Column(Text, nullable=False)
    company = Column(String(255))
    category = Column(String(255))
    complexity = Column(String(50))
    experience_level = Column(String(50))
    years_of_experience = Column(String(50))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


try:
    similarity_model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
except Exception as e:
    print(f"❌ Error loading Sentence-Transformer model: {e}")
    exit()

def export_to_excel(data, excel_path):
    try:
        df = pd.DataFrame(data)
        df = df.rename(columns={
            "question": "Question",
            "company": "Company",
            "category": "Category",
            "complexity": "Complexity",
            "experience_level": "Experience Lev",
            "years_of_experience": "Years of Experience"
        })
        df.to_excel(excel_path, index=False, engine='openpyxl')
        print(f"✅ Questions exported to Excel successfully at: {excel_path}")
    except Exception as e:
        print(f"❌ Error exporting to Excel: {e}")


def process_new_questions(questions_data):
    export_to_excel(questions_data, output_excel_path)

    engine = create_engine(DB_URL)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    newly_inserted_count = 0
    for new_question_row in questions_data:
        new_question_text = new_question_row.get("question")
        new_question_category = new_question_row.get("category")

        is_similar = False
        existing_questions_list = []
        try:
            with engine.connect() as connection:
                query = text("SELECT question FROM interview_questions WHERE category = :category;")
                result = connection.execute(query, {'category': new_question_category}).fetchall()
                existing_questions_list = [row[0] for row in result]
        except SQLAlchemyError as e:
            print(f"❌ Database filtering error for '{new_question_text}': {e}")

        if existing_questions_list:
            new_question_embedding = similarity_model.encode(new_question_text, convert_to_tensor=True)
            filtered_embeddings = similarity_model.encode(existing_questions_list, convert_to_tensor=True)
            cosine_scores = util.cos_sim(new_question_embedding, filtered_embeddings)
            similarity_threshold = 0.8

            for score in cosine_scores[0]:
                if score.item() > similarity_threshold:
                    is_similar = True
                    break

        if not is_similar:
            try:
                new_question_obj = InterviewQuestion(
                    question=new_question_row.get("question"),
                    company=new_question_row.get("company"),
                    category=new_question_row.get("category"),
                    complexity=new_question_row.get("complexity"),
                    experience_level=new_question_row.get("experience_level"),
                    years_of_experience=new_question_row.get("years_of_experience")
                )
                session.add(new_question_obj)
                session.commit()
                newly_inserted_count += 1
                print(f"✅ Inserting new question: '{new_question_text}'")
            except SQLAlchemyError as e:
                session.rollback()
                print(f"❌ Database insertion error for '{new_question_text}': {e}")
        else:
            print(f"⚠️ Skipping potential duplicate: '{new_question_text}' - already in database so not adding it")

    session.close()
    print(f"\n✅ Finished. Inserted {newly_inserted_count} new questions.")

try:
    with open(scraped_file_path, "r", encoding="utf-8") as file:
        scraped_content = file.read()
except FileNotFoundError:
    print(f"❌ Error: Scraped file not found at '{scraped_file_path}'. Please check the path.")
    exit()

prompt = f"""
You are an expert at extracting and classifying interview questions from a web page.
You will receive raw markdown/HTML from a web page. Your task is to extract ONLY valid interview questions and classify each.
For every question, return these fields in JSON:
- question: the question text (string)
- complexity: one of "Simple", "Medium", "Complex"
- experience_level: one of "Junior PM", "Senior PM", "Director", "PM"
- years_of_experience: a range like "0-1 years", "2-3 years", "3-5 years", "5-8 years", "8+ years"
- category: EXACTLY ONE of "Behavioral","Customer Obsession","Execution","Foundation","General","Growth","Leadership","Metrics","Strategy","Strategic","Technical","UX/Product Design"
- company: the company that asked the question; prefer brand/site name if present, otherwise infer from the text; if unknown, use null
Rules:
- Return ONLY a JSON object with a single key "rows" which contains an array of question objects.
- Do not include any other text, prose, or explanations in your response.
- Deduplicate identical questions (case-insensitive).
- Ignore lines that are not questions or are less than 10 characters long.
- If the company is unknown, set the value to null.
Scraped content to analyze:
{scraped_content}
Example of the ONLY expected output:
{{
  "rows": [
    {{
      "question": "How do you stay user-focused?",
      "complexity": "Medium",
      "experience_level": "PM",
      "years_of_experience": "2-3 years",
      "category": "Customer Obsession",
      "company": "Amazon"
    }}
  ]
}}
"""
print("🚀 Sending prompt to Gemini API to extract and classify questions...")
try:
    model = genai.GenerativeModel("gemini-1.5-flash")
    response = model.generate_content(prompt)
    raw_output = response.text
except Exception as e:
    print(f"❌ Error while generating content: {e}")
    exit()

clean_output = re.sub(r"^```json\s*|\s*```$", "", raw_output.strip(), flags=re.I | re.M).strip()
try:
    data = json.loads(clean_output)
    questions_data = data.get("rows", [])
    if not questions_data:
        print("⚠️ Gemini returned valid JSON, but the 'rows' array is empty.")
        exit()
except json.JSONDecodeError as e:
    print(f"❌ Error: Gemini did not return valid JSON. Error details: {e}")
    print("Raw output:")
    print(raw_output)
    exit()
process_new_questions(questions_data)
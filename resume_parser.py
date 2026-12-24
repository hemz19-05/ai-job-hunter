#parses user resume for all keywords
import PyPDF2 
import os
import io
import json
from google import genai
from google.adk.agents import Agent
from google.adk.tools import FunctionTool
from schema import ResumeData
from dotenv import load_dotenv

load_dotenv()

client = genai.Client(api_key=os.getenv('GEMINI_API_KEY'))

#extract text from pdf
def extract_pdf_text(pdf_bytes: bytes) -> str:
    reader=PyPDF2.PdfReader(io.BytesIO(pdf_bytes))
    text = ''
    for page in reader.pages:
        text += page.extract_text() or ''
    return text.strip()

pdf_tool = FunctionTool(func=extract_pdf_text)

resume_parser_agent = Agent(
    model='gemini-2.5-flash',
    name='resume_parser',
    description='Parses a resume PDF and extracts relevant information like applicant details, skills, experience, education',
    tools=[pdf_tool]
)

def parse_resume(pdf_bytes:bytes = None, keywords:str = None) -> ResumeData:
    if pdf_bytes:
        raw_text = extract_pdf_text(pdf_bytes)
        prompt = f"""
        You are a resume parser. Extract structured information from this resume text.

        Resume text:
        {raw_text} 

        Return ONLY a JSON object with this exact structure , no markdown, no explanation:

        {{
        "full_name": "string",
        "email": "string or null",
        "phone": "string or null",
        "skills": ["skill1", "skill2", ...],
        "experience": [
            {{
                "title": "Job Title",
                "company": "Company Name",
                "years": "2020-2023",
                "description": "Job description or responsibilities"
            }}],
        "education": [
            {{
                "degree": "Degree Name (Bachelor, Master, etc.)",
                "field": "Field of Study (Computer Science, Business, etc.)",
                "school": "Institution Name (University, College, etc.)",
                "years": "2015-2019"   
            }}],
        "summary": "Brief professional summary of the candidate"
        }}
        """
    elif keywords:
        prompt = f"""
        A user has provided these job-related keywords to describe themselves:
        {keywords}
        
        Build a resume profile based on these keywords.
        Return ONLY a valid JSON object with this exact structure, no markdown, no explanation:
        {{
            "full_name": "Unknown",
            "email": "null",
            "phone": "null",
            "skills": ["skill1", "skill2", ...],
            "experience": [],
            "education": [],
            "summary": "Professional with skills in X, Y, Z.."
        }}
        """
    else:
        raise ValueError('Provide either pdf_bytes or keywords')

    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=prompt
        )

    raw = response.text.strip()
    raw = raw.replace("```json", "").replace("```", "").strip()
    data = json.loads(raw)

    return ResumeData(**data)
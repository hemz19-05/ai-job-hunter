#generates a resume tailored to JD if users want it
import json
import os
import re
from html import escape
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable  
from reportlab.lib.enums import TA_CENTER
from google import genai
from google.adk.agents import Agent
from schema import ResumeData, JobListing
from dotenv import load_dotenv

load_dotenv()

client = genai.Client(api_key=os.getenv('GEMINI_API_KEY'))

def tailor_resume(resume: ResumeData, job: JobListing) -> dict:
    prompt = f"""
    You are an expert resume writer. Tailor this resume specifically for the job listing below.
    
    ORIGINAL RESUME:
    {resume.model_dump_json()}

    JOB LISTING:
    {job.model_dump_json()}

    Rewrite the resume to:
    1. Highlight skills that match the job requirements
    2. Rewrite the summary to target this specific role
    3. Emphasize relevant experience
    4. Add any keywords from the job description that the candidate qualifies 
    5. Keep it honest - don't invent experience

    Return ONLY a valid JSON object with this exact structure, no markdown, no explanation:
    {{
        "full_name": "string",
        "email": "string",
        "phone": "string",
        "summary": "tailored professional summary targeting this role", 
        "skills": ["skill1", "skill2"],
        "experience": [
            {{
                "title": "Job Title",
                "company": "Company Name",
                "years": "2020-2023",
                "description": "rewritten to highlight relevant achievements"
            }}
        ],
        "education": [
            {{
                "degree": "Degree Name",
                "field": "Field of Study",
                "school": "Institution Name",
                "years": "2015-2019"
            }}
        ],
    }}
    """
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=prompt
    )

    raw = response.text.strip()
    raw = raw.replace("```json", "").replace("```", "").strip()
    return json.loads(raw)

resume_generator_agent = Agent(
    model = 'gemini-2.5-flash',
    name = 'resume_generator',
    description = "Tailors a resume for a specific job listing and generates a PDF.",
    tools = []
    )

def clean(value) -> str:
    # reportlab treats text as markup, so & and < must be escaped
    return escape(str(value or ''), quote=False)

def build_pdf(tailored: dict, job: JobListing, output_path: str):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=15*mm,
        leftMargin=15*mm,
        topMargin=15*mm,
        bottomMargin=15*mm,      
    )
    
    styles = getSampleStyleSheet()

    name_style = ParagraphStyle('Name',
                                fontSize=22, leading=27, fontName='Helvetica-Bold',
                                textColor=colors.HexColor('#1a1a2e'),
                                alignment=TA_CENTER, spaceAfter=2)
    
    contact_style = ParagraphStyle('Contact',
                                fontSize=10, leading=13, fontName='Helvetica',
                                textColor=colors.HexColor('#555555'),
                                alignment=TA_CENTER, spaceAfter=8)
    
    section_style = ParagraphStyle('Section',
                                fontSize=11, leading=14, fontName='Helvetica-Bold',
                                textColor=colors.HexColor('#1a1a2e'),
                                spaceBefore=10, spaceAfter=4)
    
    body_style = ParagraphStyle('Body',
                                fontSize=9, fontName='Helvetica',
                                textColor=colors.HexColor('#333333'),
                                spaceAfter=3, leading=13)
    
    job_title_style = ParagraphStyle('JobTitle',
                                fontSize=10, leading=13, fontName='Helvetica-Bold',
                                textColor=colors.HexColor('#1a1a2e'),
                                spaceAfter=1)
    
    story = []

    story.append(Paragraph(clean(tailored.get('full_name')), name_style))

    contact_parts = []
    if tailored.get('email'):
        contact_parts.append(tailored['email'])
    if tailored.get('phone'):
        contact_parts.append(tailored['phone'])
    story.append(Paragraph(clean(' | '.join(contact_parts)), contact_style))
    story.append(Paragraph(f"Applying for: <b>{clean(job.title)}</b> at <b>{clean(job.company)}</b>", contact_style))
    story.append(HRFlowable(width="100%", thickness=1,
                            color=colors.HexColor('#1a1a2e'), spaceAfter=8))
    
    if tailored.get('summary'):
        story.append(Paragraph('PROFESSIONAL SUMMARY', section_style))
        story.append(HRFlowable(width="100%", thickness=0.5,
                                color=colors.HexColor('#cccccc'), spaceAfter=4))
        story.append(Paragraph(clean(tailored['summary']), body_style))

    if tailored.get('skills'):
        story.append(Paragraph('SKILLS', section_style))
        story.append(HRFlowable(width='100%', thickness=0.5,
                     color=colors.HexColor('#cccccc'), spaceAfter=4))
        skills_text = ' • '.join(tailored['skills'])
        story.append(Paragraph(clean(skills_text), body_style))

    if tailored.get('experience'):
        story.append(Paragraph('EXPERIENCE', section_style))
        story.append(HRFlowable(width='100%', thickness=0.5,
                                color=colors.HexColor('#cccccc'), spaceAfter=4))
        for exp in tailored['experience']:
            story.append(Paragraph(
                f"{clean(exp.get('title'))} - {clean(exp.get('company'))} ({clean(exp.get('years'))})", 
                job_title_style))
            story.append(Paragraph(clean(exp.get('description')), body_style))
            story.append(Spacer(1, 3*mm))

    if tailored.get('education'):
        story.append(Paragraph('EDUCATION', section_style))
        story.append(HRFlowable(width='100%', thickness=0.5,
                                color=colors.HexColor('#cccccc'), spaceAfter=4))
        for edu in tailored['education']:
            story.append(Paragraph(
                f"{clean(edu.get('degree'))} - {clean(edu.get('field'))}, {clean(edu.get('school'))} ({clean(edu.get('years'))})",
                body_style))
    
    doc.build(story)

def generate_resume(resume: ResumeData, job: JobListing, client=None) -> str:
    tailored = tailor_resume(resume, job)

    #remove invalid filename chars
    save_company = re.sub(r'[^\w\-]', '_', job.company)[:30]
    save_title = re.sub(r'[^\w\-]', '_', job.title)[:30]
    output_path = f"outputs/{save_title}_{save_company}_resume.pdf"

    os.makedirs('outputs', exist_ok=True)

    build_pdf(tailored, job, output_path)

    print(f'Resume generated: {output_path}')
    return output_path


        
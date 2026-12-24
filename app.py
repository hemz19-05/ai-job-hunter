from fastapi import FastAPI, HTTPException, UploadFile, File, Header
from schema import ResumeData, JobListing, MatchResult, EmailSubscription, ResumeGenRequest
from job_parser import parse_jobs
from resume_parser import parse_resume
from match_ranker import rank_jobs
from resume_generator import generate_resume
from google import genai
from dotenv import load_dotenv
import os

load_dotenv()

client = genai.Client(api_key=os.getenv('GEMINI_API_KEY'))

app=FastAPI(title='AI Job Hunter', version='1.0')

@app.get('/')
def root():
    return {'status': 'running', 'app': 'AI Job Hunter'}

@app.post('/parse_resume', response_model=ResumeData)
async def upload_resume(file: UploadFile = File(...)):
    if file.content_type != 'application/pdf':
        raise HTTPException(status_code=400, detail='Only PDF files are accepted')
    contents=await file.read()
    return parse_resume(pdf_bytes=contents)

@app.post('/search_jobs', response_model=list[JobListing])
def search_jobs(keywords:list[str], location:str=''):
    return parse_jobs(keywords, location)

@app.post('/rank_jobs', response_model=list[MatchResult])
def rank(resume:ResumeData, jobs:list[JobListing]):
    return rank_jobs(resume, jobs, client)

@app.post('/generate_resume')
def create_resume(request: ResumeGenRequest):
    pdf_path=generate_resume(request.resume_data, request.job, client)
    return {'pdf_path': pdf_path}

#saves the subscription, email_scheduler.py does the sending
#needs the user's Supabase access token, so nobody can change another user's alerts
@app.post('/subscribe_email')
def subscribe(sub: EmailSubscription, authorization: str = Header('')):
    from database import get_user, save_subscription
    try:
        user = get_user(authorization.removeprefix('Bearer ').strip()).user
    except Exception:
        raise HTTPException(status_code=401, detail='Sign in first')
    if user.id != sub.user_id or user.email != sub.email:
        raise HTTPException(status_code=403, detail='You can only change your own alerts')
    save_subscription(sub)
    return {'status': 'subscribed', 'email': sub.email}
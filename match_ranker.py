#ranks top 5 or 10 job matches
import json
import time
import os
from google import genai
from google.adk.agents import Agent
from google.adk.tools import FunctionTool
from schema import MatchResult, ResumeData, JobListing
from dotenv import load_dotenv

load_dotenv()

client = genai.Client(api_key=os.getenv('GEMINI_API_KEY'))

def score_jobs(resume_json: str, job_json: str) -> dict:
    prompt = f"""
    Your are a job matching and ranking expert. You will be given a JSON object containing a user's resume and a list of jobs. 
    Compare the candidate's resume with each job description and rank the jobs based on how well they match the candidate's resume.
    
    RESUME:
    {resume_json}

    JOBS:
    {job_json}

    Return ONLY a JSON object with this exact structure, no markdown, no explanation:
    {{
        "match_score": 85.5,
        "match_reason": "Strong match because candidate has X,Y,Z skills which aligns with job requirements.",
        "missing_skills": ["skill1", "skill2"],
        "required_skills": ["skill or tool the job listing asks for"],
        "education": ["qualification or years of experience the job listing asks for"]
    }}

    For required_skills and education, use only what the job listing states. Use [] if it states none.

    Scoring guide:
    - 90-100: Excellent match, candidate meets or exceeds all requirements.
    - 70-89: Good match, candidate meets most requirements.
    - 50-69: Fair match, candidate meets some requirements but lacks key skills.
    - 30-49: Poor match, candidate lacks many key skills.
    - 0-29: Very poor match, candidate does not meet requirements.
    """
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt
            )

            raw = response.text.strip()
            raw = raw.replace("```json", "").replace("```", "").strip()
            return json.loads(raw)
        except Exception as e:
            if '503' in str(e) and attempt < 2:
                print(f'Gemini busy, retrying in 5s... (attempt {attempt+1})')
                time.sleep(5)
            else:
                raise e

#lists what a job asks for without needing a resume (1 Gemini request)
def get_requirements(job: JobListing) -> dict:
    prompt = f"""
    List what this job asks for. Use only what the listing states, never guess or add typical requirements.

    JOB LISTING:
    {job.model_dump_json()}

    Return ONLY a JSON object with this exact structure, no markdown, no explanation:
    {{
        "skills": ["short name of a skill or tool"],
        "education": ["short qualification or years of experience"]
    }}
    Use [] where the listing states none.
    """
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=prompt
    )
    raw = response.text.replace("```json", "").replace("```", "").strip()
    data = json.loads(raw)
    return {key: [str(item) for item in data.get(key) or []] for key in ('skills', 'education')}

score_tool = FunctionTool(func=score_jobs)

job_ranker_agent = Agent(
    model='gemini-2.5-flash',
    name='job_ranker',
    description="Compares a user resume with job listings and ranks the jobs based on how well they match the candidate\'s resume, returning match percentage and reasoning.",
    tools=[score_tool]
)

def rank_jobs(resume: ResumeData, jobs: list[JobListing], client=None) -> list[MatchResult]:
    results = []

    resume_json = resume.model_dump_json()

    for job in jobs:
        try:
            job_json = job.model_dump_json()
            score_data = score_jobs(resume_json, job_json)

            results.append(MatchResult(
                job=job,
                match_score=score_data.get('match_score', 0.0),
                match_reason=score_data.get('match_reason', ''),
                missing_skills=score_data.get('missing_skills') or [],
                required_skills=score_data.get('required_skills') or [],
                education=score_data.get('education') or []
            ))
        except Exception as e:
            print(f'Error scoring job {job.title} @ {job.company}: {e}')
            continue

    results.sort(key=lambda x: x.match_score, reverse=True)
    return results
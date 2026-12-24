import os
from supabase import Client, create_client
from schema import ResumeData, JobListing, MatchResult, EmailSubscription
from dotenv import load_dotenv

load_dotenv()

supabase: Client = create_client(
    os.getenv('SUPABASE_URL'),
    os.getenv('SUPABASE_SERVICE_KEY')
)

#AUTH
def sign_up(email: str, password: str, full_name: str):
    response = supabase.auth.sign_up({
        'email': email,
        'password': password,
        'options': {'data': {'full_name': full_name}}
    })
    if response.user:
        supabase.table('profiles').upsert({
            'id': response.user.id,
            'email': email,
            'full_name': full_name
        }).execute()
    
    return response

def sign_in(email: str, password: str):
    return supabase.auth.sign_in_with_password({
        'email': email,
        'password': password
    })

def sign_in_google() -> str:
    response = supabase.auth.sign_in_with_oauth({
        'provider': 'google'
    })
    return response.url #redirect user to this URL for Google auth

def sign_out(jwt: str):
    supabase.auth.sign_out()

def get_user(jwt: str) -> dict:
    return supabase.auth.get_user(jwt)


#resumes
def save_resume(user_id: str, resume: ResumeData):
   data = resume.model_dump()
   data['user_id'] = user_id
   response = supabase.table('resumes').upsert(data).execute()
   return response.data

def get_resume(user_id: str) -> dict:
    response = supabase.table('resumes')\
        .select('*')\
        .eq('user_id', user_id)\
        .order('created_at', desc=True)\
        .limit(1)\
        .execute()
    return response.data[0] if response.data else None

#job searches
def save_search(user_id: str, keywords: list[str], location: str) -> str:
    response = supabase.table('job_searches').insert({
        'user_id': user_id,
        'keywords': keywords,
        'location': location
    }).execute()
    return response.data[0]['id']

def save_matches(user_id: str, search_id: str, matches: list[MatchResult]) -> list[dict]:
    rows = []
    for match in matches:
        rows.append({
            'user_id': user_id,
            'search_id': search_id,
            'title': match.job.title,
            'company': match.job.company,
            'email': match.job.email,
            'location': match.job.location,
            'description': match.job.description,
            'url': match.job.url,
            'source': match.job.source,
            'match_score': match.match_score,
            'match_reason': match.match_reason,
            'missing_skills': match.missing_skills
        })
    response = supabase.table('job_matches').insert(rows).execute()
    return response.data

#title and company of jobs this user already has, so the digest does not repeat them
def get_seen_jobs(user_id: str) -> set[tuple[str, str]]:
    response = supabase.table('job_matches')\
        .select('title, company')\
        .eq('user_id', user_id)\
        .order('created_at', desc=True)\
        .limit(1000)\
        .execute()
    return {((row['title'] or '').lower(), (row['company'] or '').lower()) for row in response.data}

def get_matches(user_id: str, limit: int=10) -> list[dict]:
    response = supabase.table('job_matches')\
        .select('*')\
        .eq('user_id', user_id)\
        .order('match_score', desc=True)\
        .limit(limit)\
        .execute()
    return response.data

#resume generations
def save_generation(user_id: str, job_match_id: str, resume_id: str, pdf_path: str) -> dict:
    response = supabase.table('resume_generations').insert({
        'user_id': user_id,
        'job_match_id': job_match_id,
        'resume_id': resume_id,
        'pdf_path': pdf_path
    }).execute()
    return response.data

def get_generations(user_id: str) -> list[dict]:
    response = supabase.table('resume_generations')\
        .select('*, job_matches(*)')\
        .eq('user_id', user_id)\
        .order('created_at', desc=True)\
        .execute()
    return response.data

#Email subscriptions
def get_subscription(user_id: str) -> dict:
    response = supabase.table('email_subscriptions')\
        .select('*')\
        .eq('user_id', user_id)\
        .limit(1)\
        .execute()
    return response.data[0] if response.data else None

def save_subscription(sub: EmailSubscription) -> dict:
    #one row per user, otherwise they would get the digest more than once
    data = sub.model_dump()
    table = supabase.table('email_subscriptions')
    if get_subscription(sub.user_id):
        response = table.update(data).eq('user_id', sub.user_id).execute()
    else:
        response = table.insert(data).execute()
    return response.data

def get_active_subscriptions() -> list[dict]:
    response = supabase.table('email_subscriptions')\
        .select('*')\
        .eq('active', True)\
        .execute()
    return response.data

def update_last_sent(subscription_id: str):
    from datetime import datetime, timezone
    supabase.table('email_subscriptions')\
        .update({'last_sent': datetime.now(timezone.utc).isoformat()})\
        .eq('id', subscription_id)\
        .execute()

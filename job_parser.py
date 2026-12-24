#scraps google search for keywords as entered/from user resume - serpapi
import os
import requests
from schema import JobListing
from serpapi import GoogleSearch
from google.adk.tools import FunctionTool
from google.adk.agents import Agent
from dotenv import load_dotenv

load_dotenv()

SERPAPI_KEY = os.getenv('SERPAPI_API_KEY')
ADZUNA_APP_ID = os.getenv('ADZUNA_APP_ID')
ADZUNA_APP_KEY = os.getenv('ADZUNA_APP_KEY')

ADZUNA_COUNTRY_MAP = {
    'malaysia': 'my',
    'singapore': 'sg',
    'united kingdom': 'gb',
    'uk': 'gb',
    'united states': 'us',
    'usa': 'us',
    'australia': 'au',
    'canada': 'ca',
    'germany': 'de',
    'france': 'fr',
    'india': 'in',
    'brazil': 'br',
    'netherlands': 'nl',
    'new zealand': 'nz',
    'poland': 'pl',
    'russia': 'ru',
    'south africa': 'za',
    'japan': 'jp',
    'china': 'cn',
    'italy': 'it',
    'denmark': 'dk',
    'sri lanka': 'lk',
    'philippines': 'ph',
    'sweden': 'se',
    'nepal': 'np',
    'argentina': 'ar',
    'austria': 'at',
    'bangladesh': 'bd',
    'belgium': 'be',
    'brazil': 'bz',
    'chile': 'cl',
    'colombia': 'co',
    'czech republic': 'cz',
    'ecuador': 'ec',
    'egypt': 'eg',
    'finland': 'fi',
    'greece': 'gr',
    'iceland': 'is',
    'indonesia': 'id',
    'ireland': 'ie',
    'mexico': 'mx',
    'pakistan': 'pk',
    'south korea': 'kr',
    'norway': 'no',
    'peru': 'pe',
    'portugal': 'pt',
    'saudi arabia': 'sa',
    'spain': 'es',
    'thailand': 'th',
    'turkey': 'tr',
    'united arab emirates': 'ae',
    'ukraine': 'ua',
    'vietnam': 'vn'
}

def get_adzuna_country(location: str) -> str:
    if not location:
        return 'us'
    location_lower = location.lower()
    for key, code in ADZUNA_COUNTRY_MAP.items():
        if key in location_lower:
            return code
    return 'us'

#parse internet
def search_serpapi(query: str, location: str='') -> list[dict]:
    return search_serpapi_page(query, location)[0]

#Google returns about 10 jobs at a time, the token fetches the next batch (1 SerpAPI search each)
def search_serpapi_page(query: str, location: str='', token: str=None) -> tuple[list[dict], str]:
    if location:
        query += f' in {location}'
    params ={
        'engine': 'google_jobs',
        'q': query,
        'api_key': SERPAPI_KEY,
        'num': 20,
        'hl': 'en'
    }
    if token:
        params['next_page_token'] = token
    
    search = GoogleSearch(params)
    results = search.get_dict()

    print(f'Full response keys: {results.keys()}')
    print(f'Error if any: {results.get("error")}')
    print(f'Jobs found: {len(results.get("jobs_results", []))}')
    next_token = results.get('serpapi_pagination', {}).get('next_page_token')
    return results.get('jobs_results', []), next_token

def search_adzuna(query: str, location: str='') -> list[dict]:
    country = get_adzuna_country(location)
    url = f'https://api.adzuna.com/v1/api/jobs/{country}/search/1'
    params = {
        'app_id': ADZUNA_APP_ID,
        'app_key': ADZUNA_APP_KEY,
        'results_per_page': 20, 
        'what': query,
        'content-type': 'application/json'
    }
    if location:
        params['where'] = location

    try:
        response = requests.get(url, params=params)
        data = response.json()
        jobs = data.get('results', [])
        print(f'Adzuna ({country}) - JOBS {len(jobs)}')
        return jobs
    except Exception as e:
        print(f'Adzuna error: {e}')
        return []

serpapi_tool = FunctionTool(func=search_serpapi)
adzuna_tool = FunctionTool(func=search_adzuna)

job_parser_agent = Agent(
        model='gemini-2.5-flash',
        name='job_parser',
        description='Searches Google Jobs and Adzuna for real-time job listings and extracts relevant job listings with user resume details and keywords',
        tools=[serpapi_tool, adzuna_tool]
    )

#share_link opens a whole Google Jobs search, apply_options go to the posting itself
def get_apply_link(job: dict) -> str:
    options = [o for o in job.get('apply_options') or [] if (o.get('link') or '').startswith(('https://', 'http://'))]
    company = (job.get('company_name') or '').lower()
    for option in options:
        site = (option.get('title') or '').lower()
        if site and company and (site in company or company in site): #the employer's own page
            return option['link']
    return options[0]['link'] if options else job.get('share_link')

def parse_serpapi_jobs(raw_jobs: list[dict], location: str='') -> list[JobListing]:
    jobs = []
    for job in raw_jobs:
        description = job.get('description') or ''

        for highlight in job.get('job_highlights', []):
            title = highlight.get('title', '')
            items = highlight.get('items', [])
            if items:
                description += f'\n\n{title}:\n' + '\n'.join(items)
        
        jobs.append(JobListing(
            title = job.get('title', 'Unknown Title'),
            company = job.get('company_name', 'Unknown Company'),
            location = job.get('location', location or 'Not specified'),
            description = description,
            url = get_apply_link(job),
            source = 'Google Jobs via SerpAPI',
            details = [str(d) for d in job.get('extensions') or []]
        ))

    return jobs

def parse_adzuna_jobs(raw_jobs: list[str]) -> list[JobListing]:
    jobs = []

    for job in raw_jobs:
        jobs.append(JobListing(
            title = job.get('title', 'Unknown Title'),
            company = job.get('company', {}).get('display_name', 'Unknown Company'),
            location = job.get('location', {}).get('display_name', 'Not Specified'),
            description = job.get('description') or '',
            url = job.get('redirect_url', None),
            source = 'Adzuna Jobs',
            details = [job[k].replace('_', '-').capitalize() for k in ('contract_time', 'contract_type') if job.get(k)]
        ))
    
    return jobs

def parse_jobs(keywords: list[str], location: str='') -> list[JobListing]:
    return parse_jobs_page(keywords, location)[0]

#returns the jobs and a token for the next batch, or None when there are no more
def parse_jobs_page(keywords: list[str], location: str='', token: str=None) -> tuple[list[JobListing], str]:
    query = ' '.join(keywords) + ' jobs'
    print(f'SERPAPI_KEY loaded:  {bool(SERPAPI_KEY)}')
    print(f'ADZUNA keys loaded: {bool(ADZUNA_APP_ID and ADZUNA_APP_KEY)}')
    print(f'Query {query} | Location {location}')

    all_jobs = []

    serpapi_raw, next_token = search_serpapi_page(query, location, token)
    all_jobs += parse_serpapi_jobs(serpapi_raw, location)

    if not token: #Adzuna sends all its results with the first batch
        adzuna_raw = search_adzuna(query=' '.join(keywords), location=location)
        all_jobs += parse_adzuna_jobs(adzuna_raw)

    print(f'Total jobs: {len(all_jobs)}')
    return all_jobs, next_token



from resume_parser import parse_resume
from job_parser import parse_jobs
from match_ranker import rank_jobs

resume = parse_resume(keywords='Python Developer, FastAPI, SQL, .NET, 3 years experience, MIT Computer Science')

jobs = parse_jobs(keywords=['Python Developer'], location='Kuala Lumpur, Malaysia')

matches = rank_jobs(resume, jobs)

print(f'Number of jobs found: {len(jobs)}')

for match in matches[:5]:
    print(f'{match.match_score}, {match.job.title} @ {match.job.company} - {match.job.location}')
    print(f'Reason: {match.match_reason}')
    print(f'Missing skills: {match.missing_skills}')
    print('---')

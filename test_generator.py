from resume_parser import parse_resume
from job_parser import parse_jobs
from resume_generator import generate_resume


resume = parse_resume(keywords='Python developer, FastAPI, SQL, .NET, 3 years experience, MIT Computer Science')

jobs = parse_jobs(keywords=['Python Developer'], location='')
job = jobs[0]

print(f'Generatin resume for {job.title} @ {job.company}')

pdf_path = generate_resume(resume, job)
print(f'PDF saved to: {pdf_path}')


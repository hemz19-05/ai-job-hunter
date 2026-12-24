from job_parser import parse_jobs

results = parse_jobs(keywords=['AI Engineer', 'AI Developer'], location='Canada')

print(f'Total jobs found: {len(results)}')
for job in results:
    print(f'{job.title} @ {job.company} — {job.location}')
    print(f'URL: {job.url}')
    print('---')
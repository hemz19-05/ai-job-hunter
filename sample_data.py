# Fictional data so the UI can be tried without API keys or an account.
from schema import ResumeData, JobListing, MatchResult

SAMPLE_RESUME = ResumeData(
    full_name='Sample Candidate',
    email='candidate@example.com',
    phone='+60 12-000 0000',
    summary='Data scientist with three years of experience building Python data pipelines and '
            'machine learning services, from first notebook to deployed API.',
    skills=['Python', 'SQL', 'FastAPI', 'scikit-learn', 'Pandas', 'Streamlit', 'Git'],
    experience=[
        {'title': 'Data Scientist', 'company': 'Example Retail & Co', 'years': '2023-2026',
         'description': 'Built demand forecasting models and served them through a FastAPI service.'},
    ],
    education=[
        {'degree': 'Master', 'field': 'Data Science', 'school': 'Example University', 'years': '2021-2023'},
    ],
)


def _match(score, title, company, location, description, reason, missing, required, education):
    return MatchResult(
        job=JobListing(title=title, company=company, location=location,
                       description=description, source='Sample data', details=['Full-time']),
        match_score=score, match_reason=reason, missing_skills=missing,
        required_skills=required, education=education)


SAMPLE_MATCHES = [
    _match(91, 'Machine Learning Engineer', 'Northlight Example Labs', 'Kuala Lumpur',
           'Ship and maintain ML services in Python.\n\nRequirements:\nPython, FastAPI, SQL, Docker',
           'Your FastAPI and forecasting work covers almost everything this role asks for.', ['Docker'],
           ['Python', 'FastAPI', 'SQL', 'Docker'], ['2 years of experience']),
    _match(78, 'Data Scientist', 'Harbour Example Bank', 'Singapore',
           'Build credit risk models with the analytics team.\n\nRequirements:\nPython, SQL, statistics, Spark',
           'Strong Python, SQL and modelling background. The team works at a larger data scale than your past roles.',
           ['Spark', 'Credit risk'], ['Python', 'SQL', 'Statistics', 'Spark'], ['Degree in a numerate subject']),
    _match(62, 'Analytics Engineer', 'Fernway Example Foods', 'Remote',
           'Own the warehouse models behind company reporting.\n\nRequirements:\nSQL, dbt, Airflow',
           'Your SQL is a good fit, but the role centres on warehouse tooling you have not listed.',
           ['dbt', 'Airflow'], ['SQL', 'dbt', 'Airflow'], []),
    _match(38, 'Senior Platform Engineer', 'Quarry Example Cloud', 'Penang',
           'Run the Kubernetes platform.\n\nRequirements:\nKubernetes, Terraform, Go',
           'This is an infrastructure role. You share Python and Git with it, but not the core skills.',
           ['Kubernetes', 'Terraform', 'Go'], ['Kubernetes', 'Terraform', 'Go'], ['5 years of experience']),
]

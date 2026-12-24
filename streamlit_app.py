# UI for AI Job Hunter. Run with: streamlit run streamlit_app.py
import hmac
import os
import re
import time
from html import escape
from urllib.parse import urlsplit

import streamlit as st
from dotenv import load_dotenv

from sample_data import SAMPLE_MATCHES, SAMPLE_RESUME
from schema import EmailSubscription, JobListing, MatchResult, ResumeData

load_dotenv()
SCORE_BATCH = 10  # each scored job is one Gemini request

st.set_page_config(page_title='AI Job Hunter', page_icon='static/icon.svg', layout='wide')
st.logo('static/logo.svg', size='large')

st.html("""
<style>
.stMainBlockContainer {max-width: 1160px; padding: 3.75rem 1.5rem 4rem}
header[data-testid="stHeader"] {border-bottom: 1px solid #D3DCDA}

/* Search band, full width */
.st-key-hero {background: #14213D; box-shadow: 0 0 0 100vmax #14213D;
              clip-path: inset(0 -100vmax); padding: 2.75rem 0 2.5rem}
.st-key-hero.st-key-hero h1 {color: #fff; font-size: 2.5rem; font-weight: 750; line-height: 1.12;
              letter-spacing: -.02em; padding: 0}
.st-key-hero p.sub {color: #C9D3E4; font-size: 1.08rem; margin: 0}
.st-key-hero [data-testid="stForm"] {background: #fff; border: 0; padding: 1rem 1.1rem 1.1rem}

.page-title {font-size: 1.9rem; font-weight: 750; letter-spacing: -.015em; margin: 1.6rem 0 0; line-height: 1.2}
.lead {color: #4A5872; margin: 0; max-width: 65ch; line-height: 1.5}

/* Results list: a radio group shown as full-width rows */
.st-key-results {padding: 0 !important; gap: 0}
.st-key-results .stElementContainer, .st-key-results .stRadio, .st-key-results .stRadio * {max-width: none}
.st-key-results .stElementContainer, .st-key-results .stRadio, .st-key-results .stRadio > div,
.st-key-results [role="radiogroup"], .st-key-results [role="radiogroup"] > * {width: 100% !important}
.st-key-results [role="radiogroup"] {gap: 0}
.st-key-results label:has(input) {width: 100%; margin: 0; padding: .85rem 1rem; border-bottom: 1px solid #D3DCDA;
              border-left: 4px solid transparent; cursor: pointer}
.st-key-results label:has(input) > div:not(:has(p)):not(:has(input)),
.st-key-results label:has(input) > div > div:not(:has(p)):not(:has(input)) {display: none}
.st-key-results label em {display: block; font-style: normal; color: #4A5872; margin-top: .2rem}
.st-key-results label:has(input):hover {background: #F1F5F4}
.st-key-results label:has(input:checked) {background: #E7F1EF; border-left-color: #0B7261}
.st-key-results label:has(input:focus-visible) {outline: 2px solid #0B7261; outline-offset: -2px}

a.google {display: block; text-align: center; padding: .6rem 1rem; border: 1px solid #8FA09C; border-radius: 6px;
          color: #14213D !important; text-decoration: none !important; font-weight: 600}
a.google:hover {background: #F1F5F4}
a.google:focus-visible {outline: 2px solid #0B7261; outline-offset: 2px}

/* Job detail */
.job h2 {font-size: 1.6rem; font-weight: 750; line-height: 1.2; letter-spacing: -.01em; margin: 0; padding: 0;
         overflow-wrap: anywhere}
.job .at {margin: .3rem 0 0; font-size: 1.05rem}
a.adzuna {display: inline-block; min-width: 116px; min-height: 23px; font-size: .88rem; line-height: 23px;
          color: #4A5872 !important}
.fit {display: flex; gap: 1.1rem; align-items: center; background: #F1F5F4; border-radius: 6px; padding: .9rem 1.1rem}
.fit strong {font-size: 1.9rem; font-weight: 750; line-height: 1; font-variant-numeric: tabular-nums}
.fit p {margin: 0; line-height: 1.45}
.good strong {color: #0B7261} .fair strong {color: #8A5A00} .low strong {color: #5A6478}
.desc {max-width: 75ch; line-height: 1.55}
.desc p {margin: 0 0 .7rem}
.desc h4 {font-size: 1rem; font-weight: 700; margin: 1.1rem 0 .35rem; padding: 0}
.desc ul {margin: 0 0 .8rem; padding-left: 1.2rem}
.desc li {margin: 0 0 .3rem; font-size: 1rem}
.steps {display: grid; grid-template-columns: repeat(3, 1fr); gap: 2rem; list-style: none; counter-reset: s;
        padding: 0 !important; margin: 0 !important}
.steps li {counter-increment: s; border-top: 3px solid #0B7261; padding: .8rem 0 0 !important; margin: 0 !important}
.steps li::before {content: counter(s); font-weight: 750; color: #0B7261}
.steps b {display: block; font-size: 1.12rem; margin: .1rem 0 .2rem}
.steps span {color: #4A5872; line-height: 1.5}
@media (max-width: 640px) {
  .steps {grid-template-columns: 1fr; gap: 1.2rem}
  .st-key-hero.st-key-hero h1 {font-size: 1.9rem}
  .st-key-hero {padding: 1.75rem 0}
  .st-key-results {max-height: 340px}
  div:has(> .st-key-results) {height: auto !important; flex-basis: auto !important}
}
</style>
""")

state = st.session_state
# entries: [{'job': JobListing, 'match': MatchResult or None, 'id': saved row id}]
for key, default in {'user': None, 'resume': None, 'resume_id': None, 'entries': [], 'pdfs': {}, 'sample': False,
                     'search': ([], ''), 'search_id': None, 'run': 0, 'searched': False,
                     'forgot': False, 'reset_client': None, 'reset_email': '', 'notice': None, 'go_home': False,
                     'next_token': None, 'page': 0, 'page_view': None, 'invited': False, 'go_account': False}.items():
    state.setdefault(key, default)


# ---------- helpers ----------
def need_keys(*names) -> bool:
    missing = [n for n in names if not os.getenv(n)]
    if missing:
        st.error(f"Add {', '.join(missing)} to your .env file, then restart the app.")
    return not missing


def show_error(action: str, error: Exception):
    print(f'{action}: {error!r}')
    text = str(error)
    if '429' in text or 'RESOURCE_EXHAUSTED' in text:
        hint = 'The Gemini quota is used up for now. Wait a minute and try again.'
    elif 'API key' in text or 'API_KEY' in text:
        hint = 'The API key was rejected. Check it in your .env file.'
    else:
        hint = 'Details are in the terminal running the app.'
    st.error(f'{action}. {hint}')


def database():
    import database as db  # imported late so the app still opens when Supabase is offline
    return db


def save_quietly(action):
    """Save for signed-in users. A database problem must not lose the on-screen result."""
    if not state.user or state.sample:
        return None
    try:
        return action(database())
    except Exception as e:
        print(f'Save failed: {e!r}')
        st.toast('Could not save this to your account. It is still available here.')
        return None


def plain(text) -> str:
    return re.sub(r'<[^>]+>', '', text or '').strip()


def tidy(text) -> str:
    """Job descriptions often arrive with stray indents and long runs of blank lines."""
    lines = '\n'.join(' '.join(line.split()) for line in plain(text).splitlines())
    return re.sub(r'\n{3,}', '\n\n', lines).strip()


def description_html(text) -> str:
    """Turn a plain-text job description into headings, bullets and paragraphs."""
    # some sites lose their line breaks, which leaves "online growth.Manage campaigns"
    joined = re.compile(r'(?<=[A-Za-z)]{3})[.!?](?=[A-Z])(?!(?:NET|Net|JS|Js|Com|IO|Io|AI|Ai)\b)')
    out, bullets, listing = [], [], False

    def flush():
        if bullets:
            out.append('<ul>' + ''.join(f'<li>{escape(b)}</li>' for b in bullets) + '</ul>')
            bullets.clear()

    for line in tidy(text).split('\n'):
        if re.search(r'highlighted with .{0,6} are preferred key ?skills', line, re.I):
            continue  # leftover page text, the highlighting itself is not in the listing
        parts = [p.strip() for p in joined.sub(lambda m: m.group() + '\n', line).split('\n') if p.strip()]
        marked = re.match(r'[•●▪◦·*–-]\s*(?=\S)', line)
        if not parts:
            listing = False
        elif marked:
            bullets.append(line[marked.end():])
        elif line.endswith(':') and len(line) < 60:
            flush()
            out.append(f'<h4>{escape(line[:-1])}</h4>')
            listing = line[:-1] in ('Qualifications', 'Responsibilities', 'Benefits', 'Requirements')
        elif listing or len(parts) > 2:
            bullets.extend(parts)
        else:
            flush()
            out.append(f"<p>{escape(' '.join(parts))}</p>")
    flush()
    return ''.join(out)


def md(text) -> str:
    """Listings come from the web, so show their text literally inside markdown labels."""
    return re.sub(r'([\\`*_{}\[\]()#+\-.!|$~:<>])', r'\\\1', ' '.join(plain(text).split()))


def split_list(text: str) -> list[str]:
    return [part.strip() for part in re.split(r'[,\n]', text) if part.strip()]


def band(score: float) -> tuple[str, str]:
    return ('good', 'green') if score >= 70 else ('fair', 'orange') if score >= 50 else ('low', 'gray')


def title(text: str, lead: str = ''):
    st.html(f'<h1 class="page-title">{escape(text)}</h1>')
    if lead:
        st.html(f'<p class="lead">{escape(lead)}</p>')


def set_resume(resume: ResumeData, sample=False):
    for field in ('email', 'phone'):
        if getattr(resume, field) == 'null':
            setattr(resume, field, None)
    if state.sample or sample:
        state.update(entries=[], searched=False)
    for entry in state.entries:  # old scores belong to the old resume
        entry.update(match=None, id=None)
    state.update(resume=resume, resume_id=None, sample=sample, pdfs={})


def store_resume():
    rows = save_quietly(lambda db: db.save_resume(state.user['id'], state.resume))
    state.resume_id = rows[0]['id'] if rows else None


def show_matches(matches, ids=None):
    state.update(entries=[{'job': m.job, 'match': m, 'id': ids[i] if ids else None} for i, m in enumerate(matches)],
                 pdfs={}, searched=True, next_token=None, run=state.run + 1)


# ---------- jobs ----------
def jobs_page():
    with st.container(key='hero'):
        st.html('<h1>Find jobs that fit your resume</h1>'
                '<p class="sub">AI Job Hunter searches live listings, scores each one against your resume and writes a tailored version for the jobs you like.</p>')
        words, place = state.search
        with st.form('search_form'):
            a, b, c = st.columns([5, 4, 2], vertical_alignment='bottom')
            words = a.text_input('Job title or skills', ', '.join(words), placeholder='Data scientist, Python',
                                 autocomplete='off')
            place = b.text_input('Location', place, placeholder='Kuala Lumpur, Malaysia', autocomplete='off')
            go = c.form_submit_button('Search jobs', type='primary', width='stretch')
    if go:
        keywords = split_list(words)
        if not keywords:
            st.warning('Enter a job title or skill to search.')
        elif need_keys('SERPAPI_API_KEY'):
            search(keywords, place.strip())
    if state.entries:
        results()
    elif state.searched:
        st.info('No listings found. Try a broader job title or a larger area.')
    else:
        landing()


def landing():
    st.space('small')
    st.html('<ol class="steps">'
            '<li><b>Add your resume</b><span>Upload a PDF or describe your skills. You can correct anything we '
            'read wrongly.</span></li>'
            '<li><b>Search live jobs</b><span>See the latest openings, ranked by how well they '
            'fit you.</span></li>'
            '<li><b>Apply with a tailored resume</b><span>Download a PDF rewritten for the job, using only your '
            'real experience.</span></li></ol>')
    st.space('small')
    with st.container(horizontal=True):
        if not state.resume and st.button('Add your resume', type='primary'):
            st.switch_page(RESUME)
        if st.button('See sample results'):
            set_resume(SAMPLE_RESUME.model_copy(deep=True), sample=True)
            show_matches(SAMPLE_MATCHES)
            st.rerun()


def search(keywords, place):
    if state.sample:  # a real search should not be scored against the made-up resume
        state.update(resume=None, sample=False)
    state.update(search=(keywords, place), entries=[], pdfs={}, search_id=None, searched=False, next_token=None,
                 run=state.run + 1)
    try:
        with st.spinner('Searching...'):
            from job_parser import parse_jobs_page
            found, state.next_token = parse_jobs_page(keywords, place)
    except Exception as e:
        show_error('The job search failed', e)
        return
    add_jobs(found)
    state.searched = True
    if state.resume and state.entries:
        score_next()
    st.rerun()


def add_jobs(found: list[JobListing]) -> int:
    """Add listings that are not in the results yet. Returns how many were new."""
    seen = {(e['job'].title.lower(), e['job'].company.lower()) for e in state.entries}
    before = len(state.entries)
    for job in found:
        key = (job.title.lower(), job.company.lower())
        if key not in seen:
            seen.add(key)
            state.entries.append({'job': job, 'match': None, 'id': None})
    return len(state.entries) - before


def load_more():
    try:
        with st.spinner('Searching...'):
            from job_parser import parse_jobs_page
            found, state.next_token = parse_jobs_page(*state.search, state.next_token)
    except Exception as e:
        show_error('Could not load more jobs', e)
        return
    new = add_jobs(found)
    st.toast(f'{new} more jobs added.' if new else 'No new jobs in this batch.')
    st.rerun()


def score_next():
    if not need_keys('GEMINI_API_KEY'):
        st.stop()
    from match_ranker import rank_jobs
    batch = [e for e in state.entries if not e['match']][:SCORE_BATCH]
    bar = st.progress(0.0)
    for i, entry in enumerate(batch):
        bar.progress(i / len(batch), text=f'Scoring job {i + 1} of {len(batch)} against your resume')
        scored = rank_jobs(state.resume, [entry['job']])  # one at a time so progress is visible
        entry['match'] = scored[0] if scored else None
    bar.empty()
    done = [e for e in batch if e['match']]
    if len(done) < len(batch):
        st.toast(f'{len(batch) - len(done)} jobs could not be scored. This is usually the Gemini quota, '
                 'so try again in a minute.')
    if not done:
        return
    state.run += 1  # the order changes, so select the new best match

    def save(db):
        if not state.search_id:
            state.search_id = db.save_search(state.user['id'], *state.search)
        return db.save_matches(state.user['id'], state.search_id, [e['match'] for e in done])
    rows = save_quietly(save)
    if rows and len(rows) == len(done):
        for entry, row in zip(done, rows):
            entry['id'] = row['id']


def results():
    if state.sample:
        st.info('Sample results: this resume and these companies, jobs and scores are made up. '
                'Search above to see real listings.')
    waiting = sum(1 for e in state.entries if not e['match'])
    order = sorted(range(len(state.entries)),
                   key=lambda i: -(state.entries[i]['match'].match_score if state.entries[i]['match'] else -1))

    with st.container(horizontal=True, vertical_alignment='bottom', horizontal_alignment='distribute'):
        scored = len(state.entries) - waiting
        floor = 0
        note = f', {scored} scored' if waiting and scored else ''
        noun = 'job' if len(state.entries) == 1 else 'jobs'
        st.markdown(f'**{len(state.entries)} {noun}**{note}', width='content')
        if scored:
            floor = st.segmented_control('Match', [0, 50, 70, 90], default=0, label_visibility='collapsed',
                                         format_func=lambda n: f'{n}% and up' if n else 'All jobs') or 0
            if floor:
                order = [i for i in order if state.entries[i]['match']
                         and state.entries[i]['match'].match_score >= floor]
        size = st.segmented_control('Jobs per page', [10, 20, 50], default=10, required=True, width='content')
    if not state.resume:
        with st.container(border=True, horizontal=True, vertical_alignment='center',
                          horizontal_alignment='distribute'):
            st.markdown('Add your resume to see how well each job fits you.', width='content')
            if st.button('Add your resume', type='primary'):
                st.switch_page(RESUME)
    elif waiting:
        count = min(waiting, SCORE_BATCH)
        if st.button(f'Score {count} more jobs' if scored else f'Score {count} jobs against my resume',
                     type='secondary' if scored else 'primary'):
            score_next()
            st.rerun()
    if not order:
        st.info('No jobs match that well. Choose a lower match to see more.')
        return

    view = (state.run, floor, size)
    if state.page_view != view:  # new search, new scores, or a changed filter: back to page 1
        state.update(page=0, page_view=view)
    pages = -(-len(order) // size)
    state.page = min(state.page, pages - 1)
    start, total = state.page * size, len(order)
    order = order[start:start + size]

    left, right = st.columns([5, 7], gap='medium')
    with left, st.container(key='results', height=680 if len(order) > 10 else 'content', border=True):
        picked = st.radio('Jobs', order, format_func=row_label, key=f'pick{state.run}_{floor}_{size}_{state.page}', label_visibility='collapsed')
    with left:
        pager(start, len(order), total, pages)
    with right:
        detail(picked if picked in order else order[0])


def pager(start: int, count: int, total: int, pages: int):
    with st.container(horizontal=True, vertical_alignment='center', horizontal_alignment='distribute'):
        st.markdown(f'{start + 1} to {start + count} of {total}', width='content')
        if pages > 1:
            with st.container(horizontal=True, width='content'):
                if st.button('Previous', disabled=state.page == 0):
                    state.page -= 1
                    st.rerun()
                if st.button('Next', disabled=state.page >= pages - 1):
                    state.page += 1
                    st.rerun()
    if state.next_token and state.page == pages - 1:
        if st.button('Load more jobs', width='stretch', help='Fetches the next batch.'):
            load_more()


def row_label(i: int) -> str:
    job, match = state.entries[i]['job'], state.entries[i]['match']
    badge = f' :{band(match.match_score)[1]}-badge[{match.match_score:.0f}% match]' if match else ''
    where = md(job.company) + (f', {md(job.location)}' if job.location else '')
    return f'**{md(job.title)}**{badge} *{where}*'  # the italic part is shown as a second line


def detail(i: int):
    entry = state.entries[i]
    job, match = entry['job'], entry['match']
    st.html(f'<div class="job"><h2>{escape(plain(job.title))}</h2><p class="at"><b>{escape(plain(job.company))}</b>'
            f'{", " + escape(plain(job.location)) if job.location else ""}</p>')

    if job.details:
        st.markdown(' '.join(f':gray-badge[{md(d)}]' for d in job.details))

    with st.container(horizontal=True):
        if i in state.pdfs:
            st.download_button('Download resume PDF', state.pdfs[i][1], state.pdfs[i][0], 'application/pdf',
                               type='primary', on_click='ignore', icon=':material/download:')
        elif state.resume and st.button('Create sample PDF' if state.sample else 'Tailor my resume', type='primary'):
            make_resume(i, entry)
        if (job.url or '').startswith(('https://', 'http://')):
            on_google = re.match(r'https?://(www\.)?google\.[a-z.]+/', job.url)  # no direct link was given
            st.link_button('Find on Google' if on_google else 'View and apply', job.url,
                           icon=':material/open_in_new:')

    if (job.source or '').startswith('Adzuna'):  # their terms ask for this label on every advert
        st.html('<a class="adzuna" href="https://www.adzuna.co.uk" target="_blank" rel="noopener">Jobs by Adzuna</a>')

    if match:
        st.html(f'<div class="fit {band(match.match_score)[0]}"><strong>{match.match_score:.0f}%</strong>'
                f'<p>{escape(match.match_reason)}</p></div>')
        if match.missing_skills:
            st.markdown('**Skills to build**')
            st.markdown(' '.join(f':gray-badge[{md(s)}]' for s in match.missing_skills))
    requirements(i, entry)
    st.markdown('**Job description**')
    st.html(f'<div class="desc">{description_html(job.description) or "<p>No description given.</p>"}</div>')
    if (job.source or '').startswith('Adzuna') or tidy(job.description).endswith(('...', '…')):
        st.caption('This is a preview. Open the job page to read the full description.')


def requirements(i: int, entry: dict):
    match = entry['match']
    if 'needs' not in entry and match and (match.required_skills or match.education):
        entry['needs'] = {'skills': match.required_skills, 'education': match.education}
    if 'needs' not in entry:
        if st.button('List skills and education', key=f'needs{state.run}_{i}', icon=':material/checklist:',
                     help='Picks out what this job asks for.') and need_keys('GEMINI_API_KEY'):
            try:
                with st.spinner('Reading the listing'):
                    from match_ranker import get_requirements
                    entry['needs'] = get_requirements(entry['job'])
            except Exception as e:
                show_error('Could not read the requirements', e)
                return
            st.rerun()
        return
    for heading, key in (('Skills required', 'skills'), ('Education and experience', 'education')):
        if entry['needs'][key]:
            st.markdown(f'**{heading}**')
            st.markdown(' '.join(f':green-badge[{md(s)}]' for s in entry['needs'][key]))
    if not any(entry['needs'].values()):
        st.caption('This listing does not name specific skills or education.')


def make_resume(i: int, entry: dict):
    job: JobListing = entry['job']
    try:
        if state.sample:  # no AI call: lays out the sample resume as it is
            from resume_generator import build_pdf
            os.makedirs('outputs', exist_ok=True)
            path = 'outputs/sample_resume.pdf'
            build_pdf(state.resume.model_dump(), job, path)
        else:
            if not need_keys('GEMINI_API_KEY'):
                return
            with st.spinner('Writing your resume for this job'):
                from resume_generator import generate_resume
                path = generate_resume(state.resume, job)
        with open(path, 'rb') as f:
            state.pdfs[i] = (os.path.basename(path), f.read())
    except Exception as e:
        show_error('Could not create the resume', e)
        return
    if entry['id'] and state.resume_id:
        save_quietly(lambda db: db.save_generation(state.user['id'], entry['id'], state.resume_id, path))
    st.rerun()


# ---------- resume ----------
def resume_page():
    title('Your resume', 'Jobs are scored against these details, and tailored resumes are written from them.')
    if state.sample:
        st.info('This is the sample resume. Add your own to replace it.')
    left, right = st.columns([5, 7], gap='large')
    with left:
        upload, describe = st.tabs(['Upload a PDF', 'Describe yourself'])
        with upload:
            file = st.file_uploader('Resume (PDF, up to 10 MB)', type='pdf')
            if st.button('Read resume', type='primary', disabled=file is None) and need_keys('GEMINI_API_KEY'):
                read_resume(pdf_bytes=file.getvalue())
        with describe:
            words = st.text_area('Your skills and experience', height=140,
                                 placeholder='Python developer, FastAPI, SQL, 3 years of experience')
            if st.button('Build profile', type='primary') and need_keys('GEMINI_API_KEY'):
                if words.strip():
                    read_resume(keywords=words)
                else:
                    st.warning('Write a few skills first.')
    with right:
        if state.resume:
            edit_resume(state.resume)
        else:
            with st.container(border=True):
                st.markdown('**Your details will appear here**')
                st.markdown('Upload a resume or describe yourself, then check the result before you search.')


def edit_resume(r: ResumeData):
    with st.form('resume_form'):
        name = st.text_input('Name', r.full_name, autocomplete='name')
        a, b = st.columns(2)
        email = a.text_input('Email', r.email or '', autocomplete='email')
        phone = b.text_input('Phone', r.phone or '', autocomplete='tel')
        summary = st.text_area('Summary', r.summary or '', height=120)
        skills = st.text_area('Skills, separated by commas', ', '.join(r.skills), height=90)
        saved = st.form_submit_button('Save and find jobs', type='primary')
    for heading, items, keys in (('Experience', r.experience, ('title', 'company', 'years', 'description')),
                                 ('Education', r.education, ('degree', 'field', 'school', 'years'))):
        if items:
            with st.expander(f'{heading} ({len(items)})'):
                for item in items:
                    st.text(', '.join(str(item[k]) for k in keys if item.get(k)))
    if not saved:
        return
    new = r.model_copy(update={
        'full_name': name.strip() or 'Unknown', 'email': email.strip() or None, 'phone': phone.strip() or None,
        'summary': summary.strip() or None, 'skills': split_list(skills)})
    if new != r:
        if state.sample:
            state.resume = new
        else:
            set_resume(new)
    if not state.resume_id:
        store_resume()
    if not state.search[0]:
        state.search = (state.resume.skills[:2], '')
    st.switch_page(JOBS)


def read_resume(**source):
    try:
        with st.spinner('Reading your resume'):
            from resume_parser import extract_pdf_text, parse_resume
            if 'pdf_bytes' in source and not extract_pdf_text(source['pdf_bytes']):
                st.error('This PDF has no readable text, so it is probably a scan. '
                         'Export it from Word or Google Docs, or describe yourself instead.')
                return
            set_resume(parse_resume(**source))
    except Exception as e:
        show_error('Could not read the resume', e)
        return
    st.rerun()


# ---------- job alerts ----------
def alerts_page():
    with st.container(width=640):
        title('Job alerts', 'Get an email each day with your 10 best new matches.')
        if not state.user:
            st.info('Sign in to turn on job alerts.')
            if st.button('Sign in', type='primary'):
                st.switch_page(ACCOUNT)
            return
        try:
            current = database().get_subscription(state.user['id']) or {}
        except Exception as e:
            show_error('Could not load your job alerts', e)
            return
        with st.form('alerts'):
            st.text_input('Send to', state.user['email'], disabled=True, autocomplete='email')
            words = st.text_input('Job title or skills', ', '.join(current.get('keywords') or state.search[0]),
                                  autocomplete='off')
            place = st.text_input('Location', current.get('location') or state.search[1], autocomplete='off')
            active = st.toggle('Email me every day', current.get('active', True))
            go = st.form_submit_button('Save job alerts', type='primary')
        if not go:
            return
        if active and not split_list(words):
            st.warning('Enter a job title or skill for your alerts.')
            return
        if active and not state.resume_id:
            st.warning('Save your resume first, because alerts are scored against it.')
            return
        try:
            database().save_subscription(EmailSubscription(
                user_id=state.user['id'], email=state.user['email'], keywords=split_list(words),
                location=place.strip() or None, active=active))
            st.success('Job alerts saved.' if active else 'Job alerts turned off.')
        except Exception as e:
            show_error('Could not save your job alerts', e)


# ---------- account ----------
def account_page():
    with st.container(width=640):
        if state.reset_client:
            new_password_form()
        elif state.user:
            title('Your account', f"Signed in as {state.user['email']}")
            show_notice()
            with st.container(horizontal=True):
                if st.button('Open saved matches', type='primary'):
                    open_saved()
                if st.button('Sign out'):
                    invited = state.invited
                    state.clear()
                    state.invited = invited
                    st.rerun()
        elif state.forgot:
            forgot_form()
        else:
            sign_in_forms()


def show_notice():
    if state.notice:
        kind, text = state.notice
        (st.success if kind == 'success' else st.error)(text)
        state.notice = None


def sign_in_forms():
    title('Sign in', 'An account saves your resume and matches, and lets you get job alerts. '
                     'You can search and tailor resumes without one.')
    show_notice()
    if not need_keys('SUPABASE_URL', 'SUPABASE_SERVICE_KEY'):
        return
    if google_ready():
        st.html(f'<a class="google" target="_self" href="{escape(google_link())}">Continue with Google</a>')
    have, new = st.tabs(['Sign in', 'Create account'])
    with have:
        with st.form('sign_in'):
            email = st.text_input('Email', autocomplete='email')
            password = st.text_input('Password', type='password', autocomplete='current-password')
            if st.form_submit_button('Sign in', type='primary'):
                authenticate(email.strip(), password)
        if st.button('Forgot password?', type='tertiary'):
            state.forgot = True
            st.rerun()
    with new, st.form('sign_up'):
        name = st.text_input('Name', autocomplete='name')
        email = st.text_input('Email', autocomplete='email')
        password = st.text_input('Password', type='password', autocomplete='new-password',
                                 help='At least 6 characters')
        if st.form_submit_button('Create account', type='primary'):
            if name.strip():
                authenticate(email.strip(), password, name.strip())
            else:
                st.warning('Enter your name.')


def app_url() -> str:
    """Where sign-in links come back to. Set APP_URL in .env if the app is behind a proxy."""
    parts = urlsplit(st.context.url or 'http://localhost:8501')
    return (os.getenv('APP_URL') or f'{parts.scheme}://{parts.netloc}').rstrip('/')


def browser_id() -> str:
    """The same for every visit from one browser. Streamlit masks this cookie afresh on each page load."""
    parts = st.context.cookies.get('_streamlit_xsrf', '').split('|')
    try:
        mask, token = bytes.fromhex(parts[1]), bytes.fromhex(parts[2])
        return bytes(b ^ mask[i % 4] for i, b in enumerate(token)).hex()
    except (IndexError, ValueError):
        return st.context.headers.get('User-Agent', '')


@st.cache_data(ttl=60, show_spinner=False)
def google_ready() -> bool:
    try:
        import auth_flow
        return auth_flow.google_enabled()
    except Exception as e:
        print(f'Could not check Google sign-in: {e!r}')
        return False


def google_link() -> str:
    import auth_flow
    # carried over, because coming back from Google starts a new session
    keep = {} if state.sample else {k: state[k] for k in ('resume', 'entries', 'search', 'searched')}
    keep['invited'] = state.invited
    return auth_flow.google_url(app_url(), browser_id(), keep)


def forgot_form():
    title('Reset your password', 'Enter your email and we will send a link to set a new password.')
    with st.form('forgot_form'):
        email = st.text_input('Email', autocomplete='email')
        go = st.form_submit_button('Send reset link', type='primary')
    if go and not email.strip():
        st.warning('Enter your email.')
    elif go:
        try:
            import auth_flow
            auth_flow.send_reset_link(email.strip(), app_url())
            st.success('If that email has an account, a reset link is on its way. It works once and expires '
                       'after an hour. Check your spam folder too.')
        except Exception as e:
            sign_in_error(e)
    if st.button('Back to sign in', type='tertiary'):
        state.forgot = False
        st.rerun()


def new_password_form():
    title('Set a new password', f'For {state.reset_email}')
    with st.form('new_password'):
        first = st.text_input('New password', type='password', autocomplete='new-password',
                              help='At least 6 characters')
        second = st.text_input('Repeat new password', type='password', autocomplete='new-password')
        go = st.form_submit_button('Save new password', type='primary')
    if not go:
        return
    if not first:
        st.warning('Enter a new password.')
    elif first != second:
        st.warning('The two passwords do not match.')
    else:
        try:
            user = state.reset_client.auth.update_user({'password': first}).user
        except Exception as e:
            sign_in_error(e)
            return
        state.reset_client = None
        state.notice = ('success', 'Password saved. You are signed in.')
        signed_in(user)
        st.rerun()


def handle_return():
    """Finish Google sign-in or a password reset when the visitor comes back to the app."""
    query = st.query_params.to_dict()
    if not ('code' in query or 'error' in query or 'flow' in query):
        return
    st.query_params.clear()  # the code works once, so a refresh must not send it again
    try:
        import auth_flow
        if 'code' not in query or 'flow' not in query:
            print(f"Sign-in did not complete: {query.get('error_description') or query.get('error') or 'no code'}")
            raise auth_flow.LinkExpired()
        kind, client, user, keep = auth_flow.finish(query['flow'], query['code'], browser_id())
    except Exception as e:
        if type(e).__name__ != 'LinkExpired':
            print(f'Sign-in failed: {e!r}')
        state.notice = ('error', 'That sign-in or reset link did not work. It may have expired or been used already. '
                                 'Please try again.')
        return
    if kind == 'reset':
        state.update(reset_client=client, reset_email=user.email, user=None, go_account=True)
        return
    state.update(keep)
    name = (user.user_metadata or {}).get('full_name') or user.email
    try:
        database().supabase.table('profiles').upsert(
            {'id': user.id, 'email': user.email, 'full_name': name}).execute()
    except Exception as e:
        print(f'Could not save the profile: {e!r}')
    signed_in(user)
    state.go_home = True


def open_saved():
    try:
        rows = database().get_matches(state.user['id'], limit=100)
    except Exception as e:
        show_error('Could not load your saved matches', e)
        return
    if not rows:
        st.info('No saved matches yet. Jobs you score while signed in are saved here.')
        return
    if state.sample:
        state.update(resume=None, sample=False)
    show_matches([MatchResult(job=JobListing(**row), match_score=row['match_score'] or 0,
                              match_reason=row['match_reason'] or '', missing_skills=row['missing_skills'] or [])
                  for row in rows], [row['id'] for row in rows])
    st.switch_page(JOBS)


def authenticate(email, password, new_name=None):
    if not email or not password:
        st.warning('Enter your email and password.')
        return
    try:
        import auth_flow
        auth = auth_flow.new_client().auth
        if new_name:
            result = auth.sign_up({'email': email, 'password': password,
                                   'options': {'data': {'full_name': new_name},
                                               'email_redirect_to': app_url() + '/account'}})
            if result.user and not result.user.identities:
                st.error('This email already has an account. Sign in, or use "Forgot password?".')
                return
            database().supabase.table('profiles').upsert(
                {'id': result.user.id, 'email': email, 'full_name': new_name}).execute()
            if not result.session:
                st.success('Account created. Open the link in your email, then sign in.')
                return
        else:
            result = auth.sign_in_with_password({'email': email, 'password': password})
    except Exception as e:
        sign_in_error(e)
        return
    signed_in(result.user)
    st.rerun()


def sign_in_error(e: Exception):
    print(f'Sign-in failed: {e!r}')
    text = str(e)
    response = getattr(e, 'response', None)
    if response is not None:
        text += ' ' + response.text
    if 'Invalid login credentials' in text:
        st.error('That email and password do not match. Try again, or use "Forgot password?".')
    elif 'Email not confirmed' in text:
        st.error('Open the confirmation link in your email first, then sign in.')
    elif 'rate limit' in text or 'rate_limit' in text or '429' in text:
        st.error('Too many emails were sent recently. Wait an hour, then try again.')
    elif 'not authorized' in text or 'not_authorized' in text:
        st.error('The email service is still in test mode and cannot send to this address.')
    elif type(e).__name__ in ('AuthApiError', 'AuthWeakPasswordError', 'AuthInvalidCredentialsError'):
        st.error(str(e))
    elif response is not None:
        st.error('The request was refused. Details are in the terminal running the app.')
    else:
        st.error('Could not reach the account database. If the Supabase project is paused, resume it in the '
                 'Supabase dashboard. You can still search and tailor resumes without an account.')


def signed_in(user):
    state.user = {'id': user.id, 'email': user.email}
    state.forgot = False
    if state.resume and not state.sample:
        store_resume()
    elif not state.sample:
        saved = save_quietly(lambda db: db.get_resume(state.user['id']))
        if saved:
            set_resume(ResumeData(**saved))
            state.resume_id = saved['id']


def invite_only():
    """If ACCESS_CODE is set, let in only people with the code or a link ending in ?invite=CODE."""
    wanted = os.getenv('ACCESS_CODE', '').strip()
    if not wanted or state.invited:
        return

    def matches(given):
        return hmac.compare_digest(given.strip().encode(), wanted.encode())

    if matches(st.query_params.get('invite', '')):
        state.invited = True
        return
    with st.container(width=440):
        title('AI Job Hunter', 'This app is invite only. Enter the code you were given.')
        with st.form('invite'):
            given = st.text_input('Invite code', type='password', autocomplete='off')
            go = st.form_submit_button('Continue', type='primary')
        if go and matches(given):
            state.invited = True
            st.rerun()
        elif go:
            time.sleep(1)  # slows down guessing
            st.error('That code is not right. Check it and try again.')
    st.stop()


handle_return()
invite_only()
JOBS = st.Page(jobs_page, title='Find jobs', url_path='jobs', default=True)
RESUME = st.Page(resume_page, title='My resume', url_path='resume')
ALERTS = st.Page(alerts_page, title='Job alerts', url_path='alerts')
ACCOUNT = st.Page(account_page, title='Account' if state.user else 'Sign in', url_path='account')
page = st.navigation([JOBS, RESUME, ALERTS, ACCOUNT], position='top')
if state.go_home:
    state.go_home = False
    st.switch_page(JOBS)
if state.go_account:  # the invite page can come first and lose the address
    state.go_account = False
    st.switch_page(ACCOUNT)
page.run()

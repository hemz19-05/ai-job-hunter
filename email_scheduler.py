#emails each subscriber their top 5 new job matches daily - Gmail or Resend
import io
import os
import smtplib
import ssl
import sys
from contextlib import nullcontext, redirect_stdout
from email.message import EmailMessage
from html import escape
import resend
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from google.adk.agents import Agent
from schema import ResumeData, JobListing, MatchResult
from database import get_active_subscriptions, get_resume, get_seen_jobs, save_search, save_matches, update_last_sent
from job_parser import parse_jobs_page
from match_ranker import rank_jobs
from dotenv import load_dotenv

load_dotenv()

resend.api_key = os.getenv('RESEND_API_KEY')

#Set SMTP_USER and SMTP_PASSWORD to send from a mailbox such as Gmail (use an app password).
#This can email anyone. Without them, Resend is used.
SMTP_HOST = os.getenv('SMTP_HOST') or 'smtp.gmail.com'
SMTP_USER = os.getenv('SMTP_USER') or ''
SMTP_PASSWORD = (os.getenv('SMTP_PASSWORD') or '').replace(' ', '')

#Resend's test sender only delivers to the Resend account owner. To email other people,
#verify a domain in Resend and set RESEND_FROM=AI Job Hunter <jobs@yourdomain.com> in .env
RESEND_FROM = os.getenv('RESEND_FROM') or 'AI Job Hunter <onboarding@resend.dev>'
DIGEST_JOBS = 5 #most jobs in one email
DIGEST_HOUR = int(os.getenv('DIGEST_HOUR') or 8)
#Most job searches per person per day. Google gives about 10 jobs per search, and many are repeats.
DIGEST_MAX_SEARCHES = int(os.getenv('DIGEST_MAX_SEARCHES') or 2)
DIGEST_TIMEZONE = os.getenv('DIGEST_TIMEZONE') or 'Asia/Kuala_Lumpur'


def build_email_html(matches: list[MatchResult], user_name: str) -> str:
    jobs_html = ''
    for i, match in enumerate(matches[:DIGEST_JOBS], 1):
        missing = escape(', '.join(match.missing_skills[:3])) if match.missing_skills else 'None'
        #Adzuna's terms ask for this label on every one of their adverts
        credit = '''<p style="margin:8px 0 0 0; font-size:13px;">
                <a href="https://www.adzuna.co.uk" style="color:#555; display:inline-block; min-width:116px;
                   line-height:23px;">Jobs by Adzuna</a></p>''' if (match.job.source or '').startswith('Adzuna') else ''
        jobs_html += f"""
        <div style="background:#f8f9fa; border-left:4px solid #1a1a2e;
                    padding:15px; margin-bottom:15px; border-radius:4px;">
            <h3 style="margin:0 0 5px 0; color:#1a1a2e;">
                #{i} {escape(match.job.title)}
            </h3>
            <p style="margin:0 0 5px 0; color:#555;">
                🏢 {escape(match.job.company)} &nbsp;|&nbsp; 📍 {escape(match.job.location or 'Not specified')}
            </p>
            <p style="margin:0 0 8px 0;">
                <span style="background:#1a1a2e; color:white; padding:3px 8px;
                             border-radius:12px; font-size:13px;">
                    {match.match_score:.0f}% Match
                </span>
            </p>
            <p style="margin:0 0 5px 0; color:#333; font-size:14px;">
                {escape(match.match_reason)}
            </p>
            <p style="margin:0 0 8px 0; color:#888; font-size:13px;">
                <b>Skills to develop:</b> {missing}
            </p>
            <a href="{escape(match.job.url or '#')}"
               style="background:#1a1a2e; color:white; padding:8px 16px;
                      text-decoration:none; border-radius:4px; font-size:13px;">
                View Job →
            </a>
            {credit}
        </div>
        """

    return f"""
    <html>
    <body style="font-family:Arial,sans-serif; max-width:650px;
                 margin:0 auto; padding:20px; color:#333;">
        <div style="background:#1a1a2e; padding:25px; border-radius:8px;
                    text-align:center; margin-bottom:25px;">
            <h1 style="color:white; margin:0; font-size:24px;">🎯 AI Job Hunter</h1>
            <p style="color:#aaa; margin:8px 0 0 0;">Your Daily Job Digest</p>
        </div>
        <p style="font-size:16px;">Hi <b>{escape(user_name)}</b>,</p>
        <p>Here are your <b>top {min(len(matches), DIGEST_JOBS)} job matches</b> for today:</p>
        {jobs_html}
        <div style="border-top:1px solid #eee; margin-top:25px;
                    padding-top:15px; text-align:center; color:#888; font-size:12px;">
            <p>You're receiving this because you subscribed to AI Job Hunter daily digests.
            To stop, turn off Job alerts in the app.</p>
            <p>Built with ❤️ by AI Job Hunter</p>
        </div>
    </body>
    </html>
    """

def send_smtp(to_email: str, subject: str, html: str):
    message = EmailMessage()
    message['From'] = f'AI Job Hunter <{SMTP_USER}>'
    message['To'] = to_email
    message['Subject'] = subject
    message.set_content('Open this email in an app that shows HTML to see your job matches.')
    message.add_alternative(html, subtype='html')
    with smtplib.SMTP_SSL(SMTP_HOST, 465, context=ssl.create_default_context(), timeout=30) as server:
        server.login(SMTP_USER, SMTP_PASSWORD)
        server.send_message(message)

def send_email(to_email: str, user_name: str, matches: list[MatchResult]) -> bool:
    try:
        html = build_email_html(matches, user_name)
        subject = f'Your Top {min(len(matches), DIGEST_JOBS)} Job Matches Today'
        if SMTP_USER and SMTP_PASSWORD:
            send_smtp(to_email, subject, html)
            print(f'Email sent to {to_email}')
            return True
        response = resend.Emails.send({
            'from': RESEND_FROM,
            'to': [to_email],
            'subject': subject,
            'html': html
        })
        print(f'Email sent to {to_email} - ID: {response["id"]}')
        return True
    except Exception as e:
        print(f'Email error for {to_email}: {e}')
        return False
    
email_agent = Agent(    
    model='gemini-2.5-flash',
    name='email_scheduler',
    description='Sends daily job emails to subscribed users with their top matches',
    tools=[]
)

def send_digest(sub: dict) -> str:
    resume_data = get_resume(sub['user_id'])
    if not resume_data:
        return 'skipped, no resume saved'

    location = sub['location'] or ''
    seen = get_seen_jobs(sub['user_id'])
    new_jobs, found, token = [], 0, None
    for _ in range(DIGEST_MAX_SEARCHES):
        try:
            jobs, token = parse_jobs_page(sub['keywords'], location, token)
        except Exception:
            if not new_jobs:
                raise
            break #send what the first search found
        found += len(jobs)
        for job in jobs:
            key = (job.title.lower(), job.company.lower())
            if key not in seen:
                seen.add(key)
                new_jobs.append(job)
        if len(new_jobs) >= DIGEST_JOBS or not token:
            break
    if not new_jobs:
        return f'nothing sent, none of the {found} jobs found are new'

    matches = rank_jobs(ResumeData(**resume_data), new_jobs)
    if not matches:
        raise RuntimeError('no jobs could be scored')

    top_matches = matches[:DIGEST_JOBS]
    if not send_email(sub['email'], resume_data.get('full_name') or 'Job Seeker', top_matches):
        raise RuntimeError('the email could not be sent')

    #saved after sending, so a failed email is tried again the next day
    #only the emailed jobs are saved, so the others can still be sent another day
    search_id = save_search(sub['user_id'], sub['keywords'], location)
    save_matches(sub['user_id'], search_id, top_matches)
    update_last_sent(sub['id'])
    return f'sent {len(top_matches)} jobs ({found} found, {len(new_jobs)} new, {len(matches)} scored)'

#returns how many people could not be emailed
def run_daily_emails() -> int:
    subscriptions = get_active_subscriptions()
    print(f'Daily digest: {len(subscriptions)} active subscribers')

    #logs of a public GitHub repo are public, so keep names, emails and searches out of them
    private = os.getenv('GITHUB_ACTIONS') == 'true'
    failed = 0
    for number, sub in enumerate(subscriptions, 1):
        try:
            with redirect_stdout(io.StringIO()) if private else nullcontext():
                result = send_digest(sub)
        except Exception as e:
            failed += 1
            result = f'failed, {type(e).__name__}' if private else f'failed, {e}'
            if isinstance(e, RuntimeError):
                result = f'failed, {e}'
        print(f'Subscriber {number}: {result}')

    print(f'Daily digest complete, {failed} failed')
    return failed

def schedule_email():
    scheduler = BlockingScheduler(timezone=DIGEST_TIMEZONE)
    scheduler.add_job(
        run_daily_emails,
        trigger=CronTrigger(hour=DIGEST_HOUR, minute=0, timezone=DIGEST_TIMEZONE),
        id='daily_digest',
        name='Daily Job Digest',
        replace_existing=True,
        coalesce=True,
        misfire_grace_time=3600
    )
    print(f'Digest scheduled daily at {DIGEST_HOUR:02d}:00 ({DIGEST_TIMEZONE}). Keep this window open, Ctrl+C to stop.')
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        print('Scheduler stopped.')

if __name__=='__main__':
    #python email_scheduler.py        -> send every day
    #python email_scheduler.py --now  -> send once now, for testing
    if '--now' in sys.argv:
        sys.exit(1 if run_daily_emails() else 0)
    else:
        schedule_email()

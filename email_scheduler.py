#schedules and sends top 5 job matches daily - resend
import os
import sys
from html import escape
import resend
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from google.adk.agents import Agent
from schema import ResumeData, JobListing, MatchResult
from database import get_active_subscriptions, get_resume, save_search, save_matches, update_last_sent
from job_parser import parse_jobs
from match_ranker import rank_jobs
from dotenv import load_dotenv

load_dotenv()

resend.api_key = os.getenv('RESEND_API_KEY')

#Resend's test sender only delivers to the Resend account owner. To email other people,
#verify a domain in Resend and set RESEND_FROM=AI Job Hunter <jobs@yourdomain.com> in .env
RESEND_FROM = os.getenv('RESEND_FROM') or 'AI Job Hunter <onboarding@resend.dev>'
DIGEST_HOUR = int(os.getenv('DIGEST_HOUR') or 8)
DIGEST_TIMEZONE = os.getenv('DIGEST_TIMEZONE') or 'Asia/Kuala_Lumpur'


def build_email_html(matches: list[MatchResult], user_name: str) -> str:
    jobs_html = ''
    for i, match in enumerate(matches[:10], 1):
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
        <p>Here are your <b>top {min(len(matches), 10)} job matches</b> for today:</p>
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

def send_email(to_email: str, user_name: str, matches: list[MatchResult]) -> bool:
    try:
        html = build_email_html(matches, user_name)
        response = resend.Emails.send({
            'from': RESEND_FROM,
            'to': [to_email],
            'subject': f'Your Top {min(len(matches), 10)} Job Matches Today',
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

def run_daily_emails():
    print('Running daily job digest...')
    subscriptions = get_active_subscriptions()
    print(f'Active subcribers: {len(subscriptions)}')
    
    for sub in subscriptions:
        try:
            user_id = sub['user_id']
            email = sub['email']
            keywords = sub['keywords']
            location = sub['location'] or ''

            print(f'Processing: {email}')

            resume_data = get_resume(user_id)
            if not resume_data:
                print(f'No resume found for {email}, skipping')
                continue 

            resume = ResumeData(**resume_data)

            jobs = parse_jobs(keywords=keywords, location=location)
            if not jobs:
                print(f'No jobs found for {email}, skipping')
                continue

            matches = rank_jobs(resume, jobs)
            if not matches:
                print(f'No jobs could be scored for {email}, skipping')
                continue
            top_matches = matches[:10]

            search_id = save_search(user_id, keywords, location)
            save_matches(user_id, search_id, matches)

            user_name = resume_data.get('full_name') or 'Job Seeker'
            sent = send_email(email, user_name, top_matches)

            if sent:
                update_last_sent(sub['id'])
                print(f'Done for {email} - {len(top_matches)} jobs sent.')

        except Exception as e:
            print(f'Error processing {sub.get("email", "unknown")}: {e}')
            continue
    
    print('Daily digest complete!')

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
        run_daily_emails()
    else:
        schedule_email()

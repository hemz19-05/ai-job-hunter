import resend
import os
from dotenv import load_dotenv

load_dotenv()

key = os.getenv('RESEND_API_KEY')
print(f'Key loaded: {bool(key)}')
print(f'Key preview: {key[:8] if key else "None"}...')
print(f'Key length: {len(key) if key else 0}')

resend.api_key = key

try:
    response = resend.Emails.send({
        'from': 'onboarding@resend.dev',
        'to': 'delivered@resend.dev',
        'subject': 'Test email',
        'html': '<p>Test from AI Job Hunter</p>'
    })
    print(f'Success! Email ID: {response}')
except Exception as e:
    print(f'Error: {e}')
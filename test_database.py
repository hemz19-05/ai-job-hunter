from database import sign_in
from dotenv import load_dotenv
import os
load_dotenv()

# add to test_database.py
from database import sign_in

result = sign_in('', '')
print('USER ID:', result.user.id)
print('Email:', result.user.email)
print('Session:', bool(result.session))

from pydantic import BaseModel, EmailStr
from typing import Optional

class UserCreate(BaseModel):
    email: EmailStr
    full_name: str

class UserResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: str

#for parsing resume
class ResumeData(BaseModel):
    full_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    skills: list[str] = []
    experience: list[dict] = []
    education: list[dict] = []
    summary: Optional[str] = None

#for parsing internet
class JobListing(BaseModel):
    title: str
    company: str
    email: Optional[str] = None
    location: Optional[str] = None
    description: str
    url: Optional[str] = None
    source: Optional[str] = None
    details: list[str] = [] #salary, job type, date posted

#for match ranking
class MatchResult(BaseModel):
    job: JobListing
    match_score: float
    match_reason: str
    missing_skills: list[str] = []
    required_skills: list[str] = []
    education: list[str] = []

#for scheduling email
class EmailSubscription(BaseModel):
    user_id: str
    email: EmailStr
    keywords: list[str] = []
    location: Optional[str] = None
    active: bool = True

#for resume generation
class ResumeGenRequest(BaseModel):
    user_id: str
    job: JobListing
    resume_data: ResumeData







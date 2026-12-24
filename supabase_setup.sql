-- AI Job Hunter: tables used by database.py.
-- Only needed for a NEW Supabase project. Run once in the SQL Editor.
-- RLS is on with no policies, so only the server's service key can read or write.

create table if not exists profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  email text not null,
  full_name text,
  created_at timestamptz not null default now()
);

create table if not exists resumes (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  full_name text,
  email text,
  phone text,
  skills jsonb not null default '[]',
  experience jsonb not null default '[]',
  education jsonb not null default '[]',
  summary text,
  created_at timestamptz not null default now()
);

create table if not exists job_searches (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  keywords jsonb not null default '[]',
  location text,
  created_at timestamptz not null default now()
);

create table if not exists job_matches (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  search_id uuid references job_searches(id) on delete cascade,
  title text,
  company text,
  email text,
  location text,
  description text,
  url text,
  source text,
  match_score double precision,
  match_reason text,
  missing_skills jsonb not null default '[]',
  created_at timestamptz not null default now()
);

create table if not exists resume_generations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  job_match_id uuid references job_matches(id) on delete cascade,
  resume_id uuid references resumes(id) on delete set null,
  pdf_path text,
  created_at timestamptz not null default now()
);

create table if not exists email_subscriptions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null unique references auth.users(id) on delete cascade,
  email text not null,
  keywords jsonb not null default '[]',
  location text,
  active boolean not null default true,
  last_sent timestamptz,
  created_at timestamptz not null default now()
);

create index if not exists resumes_user_idx on resumes (user_id, created_at desc);
create index if not exists job_matches_user_idx on job_matches (user_id, match_score desc);

alter table profiles enable row level security;
alter table resumes enable row level security;
alter table job_searches enable row level security;
alter table job_matches enable row level security;
alter table resume_generations enable row level security;
alter table email_subscriptions enable row level security;

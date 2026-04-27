-- FedHealth Supabase Setup
-- Run this in your Supabase SQL Editor once

CREATE TABLE users (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    role TEXT DEFAULT 'user',
    created_at TIMESTAMPTZ DEFAULT now(),
    last_login TIMESTAMPTZ
);

CREATE TABLE training_runs (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    started_by TEXT NOT NULL,
    started_at TIMESTAMPTZ DEFAULT now(),
    completed_at TIMESTAMPTZ,
    status TEXT DEFAULT 'training',
    n_clients INT,
    n_rounds INT,
    local_epochs INT,
    lr FLOAT,
    noise_multiplier FLOAT,
    final_accuracy FLOAT,
    centralized_accuracy FLOAT,
    epsilon FLOAT,
    delta FLOAT
);

CREATE TABLE round_metrics (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    run_id UUID REFERENCES training_runs(id) ON DELETE CASCADE,
    round_number INT,
    accuracy FLOAT,
    loss FLOAT,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE client_stats (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    run_id UUID REFERENCES training_runs(id) ON DELETE CASCADE,
    round_number INT,
    hospital_id INT,
    hospital_name TEXT,
    accuracy FLOAT,
    loss FLOAT,
    n_samples INT
);

CREATE TABLE patient_data (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    hospital_id INT,
    glucose FLOAT,
    blood_pressure FLOAT,
    outcome INT,
    created_at TIMESTAMPTZ DEFAULT now()
);

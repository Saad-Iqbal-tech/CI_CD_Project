-- TaskFlow database initialisation.
-- PostgreSQL runs this file once, the first time it starts with an empty data
-- directory. Each microservice owns one schema and never reads the other's.

CREATE SCHEMA IF NOT EXISTS taskflow_users;
CREATE SCHEMA IF NOT EXISTS taskflow_tasks;

CREATE TABLE IF NOT EXISTS taskflow_users.users (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    email       VARCHAR(255) NOT NULL UNIQUE,
    role        VARCHAR(100) NOT NULL DEFAULT 'Member',
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS taskflow_tasks.tasks (
    id                SERIAL PRIMARY KEY,
    title             VARCHAR(200) NOT NULL,
    description       TEXT         NOT NULL DEFAULT '',
    status            VARCHAR(20)  NOT NULL DEFAULT 'todo'
                      CHECK (status IN ('todo', 'in_progress', 'done')),
    priority          VARCHAR(10)  NOT NULL DEFAULT 'medium'
                      CHECK (priority IN ('low', 'medium', 'high')),
    due_date          DATE,
    -- Refers to a user owned by User Service. There is no foreign key on
    -- purpose: Task Service checks the user through User Service's REST API.
    assigned_user_id  INTEGER,
    created_at        TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_tasks_status ON taskflow_tasks.tasks (status);
CREATE INDEX IF NOT EXISTS idx_tasks_assigned_user ON taskflow_tasks.tasks (assigned_user_id);

-- Sample users so the first task can be assigned straight away.
INSERT INTO taskflow_users.users (name, email, role) VALUES
    ('Sample Developer', 'developer@example.com', 'Developer'),
    ('Sample Tester',    'tester@example.com',    'Tester'),
    ('Sample Manager',   'manager@example.com',   'Manager')
ON CONFLICT (email) DO NOTHING;

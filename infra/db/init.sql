CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE IF NOT EXISTS fiscal_calendar (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    fiscal_year INT NOT NULL,
    period INT NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    UNIQUE (fiscal_year, period)
);

INSERT INTO fiscal_calendar (fiscal_year, period, start_date, end_date)
SELECT EXTRACT(YEAR FROM CURRENT_DATE), 1, DATE_TRUNC('year', CURRENT_DATE), DATE_TRUNC('year', CURRENT_DATE) + INTERVAL '1 month' - INTERVAL '1 day'
WHERE NOT EXISTS (
    SELECT 1 FROM fiscal_calendar WHERE fiscal_year = EXTRACT(YEAR FROM CURRENT_DATE) AND period = 1
);

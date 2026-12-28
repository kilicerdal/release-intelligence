CREATE TABLE accounts (
    id text PRIMARY KEY,
    currency text NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
    opening bigint NOT NULL CHECK (opening > 0),
    available bigint NOT NULL CHECK (available >= 0),
    UNIQUE (id, currency)
);

-- One idempotency domain per account. The intentionally faulty provider changes
-- token on retry so a constraint on token alone cannot enforce the business rule.
CREATE TABLE debits (
    account text NOT NULL,
    transfer text NOT NULL,
    token text NOT NULL,
    minor bigint NOT NULL CHECK (minor > 0),
    currency text NOT NULL,
    available_after bigint NOT NULL CHECK (available_after >= 0),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (account, token),
    FOREIGN KEY (account, currency) REFERENCES accounts (id, currency)
);
CREATE INDEX by_transfer ON debits (account, transfer);

CREATE TABLE journal (
    revision text PRIMARY KEY,
    receipt jsonb NOT NULL CHECK (jsonb_typeof(receipt) = 'object')
);

CREATE TABLE IF NOT EXISTS reviews (
    owner_id TEXT NOT NULL,
    id TEXT NOT NULL,
    paper TEXT NOT NULL,
    revision TEXT NOT NULL,
    page INTEGER NOT NULL CHECK (page > 0),
    start_word INTEGER,
    end_word INTEGER,
    x REAL,
    y REAL,
    line INTEGER CHECK (line > 0),
    source TEXT NOT NULL CHECK (source IN ('main.tex', 'references.bib')),
    quote TEXT NOT NULL CHECK (length(quote) <= 2000),
    kind TEXT NOT NULL CHECK (kind IN ('edit', 'question', 'check')),
    body TEXT NOT NULL CHECK (length(body) BETWEEN 1 AND 4000),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    issue INTEGER CHECK (issue > 0),
    PRIMARY KEY (owner_id, id),
    CHECK (
        (start_word IS NULL AND end_word IS NULL AND x IS NULL AND y IS NULL)
        OR (start_word IS NOT NULL AND end_word IS NOT NULL AND start_word >= 0
            AND end_word >= start_word AND x IS NULL AND y IS NULL)
        OR (start_word IS NULL AND end_word IS NULL AND x IS NOT NULL AND y IS NOT NULL
            AND x BETWEEN 0 AND 1 AND y BETWEEN 0 AND 1)
    )
);

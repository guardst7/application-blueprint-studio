-- Editable discovery metadata is separate from immutable imported package entries.
CREATE TABLE metadata_categories (
    category_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK(length(trim(name))>0)
) STRICT;
CREATE TABLE metadata_technologies (
    technology_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK(length(trim(name))>0)
) STRICT;
CREATE TABLE metadata_platforms (
    platform_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK(length(trim(name))>0)
) STRICT;
CREATE TABLE blueprint_metadata (
    blueprint_key TEXT PRIMARY KEY REFERENCES blueprints(blueprint_key) ON DELETE CASCADE,
    name TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    category_id INTEGER REFERENCES metadata_categories(category_id) ON DELETE SET NULL,
    generation_instructions TEXT NOT NULL DEFAULT '',
    prerequisites TEXT NOT NULL DEFAULT ''
) STRICT;
CREATE TABLE blueprint_metadata_technologies (
    blueprint_key TEXT NOT NULL REFERENCES blueprint_metadata(blueprint_key) ON DELETE CASCADE,
    technology_id INTEGER NOT NULL REFERENCES metadata_technologies(technology_id) ON DELETE CASCADE,
    PRIMARY KEY(blueprint_key, technology_id)
) STRICT;
CREATE TABLE blueprint_metadata_platforms (
    blueprint_key TEXT NOT NULL REFERENCES blueprint_metadata(blueprint_key) ON DELETE CASCADE,
    platform_id INTEGER NOT NULL REFERENCES metadata_platforms(platform_id) ON DELETE CASCADE,
    PRIMARY KEY(blueprint_key, platform_id)
) STRICT;
CREATE TABLE blueprint_metadata_keywords (
    blueprint_key TEXT NOT NULL REFERENCES blueprint_metadata(blueprint_key) ON DELETE CASCADE,
    keyword TEXT NOT NULL COLLATE NOCASE CHECK(length(trim(keyword))>0),
    PRIMARY KEY(blueprint_key, keyword)
) STRICT;
CREATE INDEX blueprint_metadata_category_idx ON blueprint_metadata(category_id);
CREATE INDEX blueprint_metadata_technology_idx ON blueprint_metadata_technologies(technology_id, blueprint_key);
CREATE INDEX blueprint_metadata_platform_idx ON blueprint_metadata_platforms(platform_id, blueprint_key);
CREATE INDEX blueprint_metadata_keyword_idx ON blueprint_metadata_keywords(keyword, blueprint_key);

INSERT INTO metadata_categories(name) VALUES ('Desktop App'),('Mobile App'),('Web App'),('Web/PWA App');
INSERT INTO metadata_technologies(name) VALUES
    ('Python'),('Tkinter'),('Flask'),('Waitress'),('Jinja2'),('SQLite'),('HTML'),('CSS');
INSERT INTO metadata_platforms(name) VALUES ('Windows'),('Linux'),('macOS'),('Android'),('iOS'),('Web Browser');
INSERT INTO blueprint_metadata(blueprint_key,name,description,category_id,generation_instructions,prerequisites)
SELECT b.blueprint_key,
       CASE b.blueprint_key WHEN 'python-tkinter' THEN 'Python Tkinter Desktop'
            WHEN 'python-web' THEN 'Python Web Application' ELSE b.blueprint_key END,
       CASE b.blueprint_key
            WHEN 'python-tkinter' THEN 'Independent desktop starter with reusable Tkinter UI patterns, local SQLite records, diagnostics, optional examples, and Windows and Linux launchers.'
            WHEN 'python-web' THEN 'Independent Flask and Waitress web application starter with SQLite, validated CRUD forms, responsive light and dark themes, and a local records example.'
            ELSE '' END,
       (SELECT category_id FROM metadata_categories WHERE name=CASE b.blueprint_key
            WHEN 'python-tkinter' THEN 'Desktop App' WHEN 'python-web' THEN 'Web App' ELSE '' END),
       CASE b.blueprint_key
            WHEN 'python-tkinter' THEN 'Use this blueprint for an independent Python desktop application. Preserve its layered Tkinter/ttk structure, configuration and persistence conventions, diagnostics, tests, and Windows/Linux launchers. Keep generated project content separate from Application Blueprint Studio.'
            WHEN 'python-web' THEN 'Use this blueprint for an independent Python web application. Preserve its Flask/Jinja2 structure, Waitress serving, SQLite persistence, validation, themes, tests, and documented launch workflow. Keep generated project content separate from Application Blueprint Studio.'
            ELSE '' END,
       CASE b.blueprint_key
            WHEN 'python-tkinter' THEN 'Python 3.12 or later with Tcl/Tk and SQLite 3.38 or later. Native desktop verification requires a Windows or Linux desktop; standalone packaging checks need the documented local packaging tools.'
            WHEN 'python-web' THEN 'Python 3.12 or later with SQLite 3.38 or later. Create the generated project virtual environment and install its pinned requirements before launch; the generated project uses Flask, Waitress, and Jinja2.'
            ELSE '' END
FROM blueprints b;
INSERT INTO blueprint_metadata_technologies
SELECT m.blueprint_key,t.technology_id FROM blueprint_metadata m CROSS JOIN metadata_technologies t
WHERE (m.blueprint_key='python-tkinter' AND t.name IN ('Python','Tkinter','SQLite'))
   OR (m.blueprint_key='python-web' AND t.name IN ('Python','Flask','Waitress','Jinja2','SQLite','HTML','CSS'));
INSERT INTO blueprint_metadata_platforms
SELECT m.blueprint_key,p.platform_id FROM blueprint_metadata m CROSS JOIN metadata_platforms p
WHERE m.blueprint_key IN ('python-tkinter','python-web') AND p.name IN ('Windows','Linux');
INSERT INTO blueprint_metadata_keywords(blueprint_key,keyword)
SELECT seed.blueprint_key,seed.keyword FROM (
    SELECT 'python-tkinter' AS blueprint_key,'desktop' AS keyword UNION ALL
    SELECT 'python-tkinter','SQLite' UNION ALL SELECT 'python-tkinter','diagnostics' UNION ALL SELECT 'python-tkinter','offline' UNION ALL
    SELECT 'python-web','CRUD' UNION ALL SELECT 'python-web','data-driven' UNION ALL SELECT 'python-web','records' UNION ALL
    SELECT 'python-web','responsive' UNION ALL SELECT 'python-web','SQLite'
) AS seed WHERE EXISTS (SELECT 1 FROM blueprint_metadata m WHERE m.blueprint_key=seed.blueprint_key);

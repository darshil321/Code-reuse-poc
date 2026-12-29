CREATE TABLE repos (
  name STRING(200) NOT NULL,
  origin STRING(MAX) NOT NULL,
  commit STRING(64),
  is_private BOOL NOT NULL,
  functions INT64 NOT NULL,
  model STRING(200) NOT NULL,
  build STRING(64),
  words BYTES(MAX),
  published_at TIMESTAMP NOT NULL OPTIONS (allow_commit_timestamp = true),
) PRIMARY KEY (name);

CREATE TABLE functions (
  id STRING(300) NOT NULL,
  repo STRING(200) NOT NULL,
  lang STRING(32) NOT NULL,
  path STRING(MAX) NOT NULL,
  line INT64 NOT NULL,
  end_line INT64 NOT NULL,
  kind STRING(32) NOT NULL,
  name STRING(MAX) NOT NULL,
  parent STRING(MAX) NOT NULL,
  name_key STRING(MAX) NOT NULL,
  file_name STRING(MAX) NOT NULL,
  exported BOOL NOT NULL,
  in_test_dir BOOL NOT NULL,
  signature STRING(MAX) NOT NULL,
  doc STRING(MAX) NOT NULL,
  users INT64 NOT NULL,
  has_test BOOL NOT NULL,
  changes_30d INT64 NOT NULL,
  owner STRING(MAX) NOT NULL,
  package STRING(MAX) NOT NULL,
  words STRING(MAX) NOT NULL,
  identifiers STRING(MAX) NOT NULL,
  identifier_chars INT64 NOT NULL,
  about ARRAY<FLOAT32>(vector_length=>256) NOT NULL,
  code ARRAY<FLOAT32>(vector_length=>256) NOT NULL,
  digest STRING(40) NOT NULL,
  repo_token TOKENLIST AS (TOKEN(repo)) HIDDEN,
  word_tokens TOKENLIST AS (TOKENIZE_FULLTEXT(words)) HIDDEN,
  identifier_tokens TOKENLIST AS (TOKENIZE_FULLTEXT(identifiers)) HIDDEN,
) PRIMARY KEY (id);

CREATE INDEX functions_by_name ON functions(name_key) STORING (repo, lang, users, exported);

CREATE INDEX functions_by_place ON functions(repo, path) STORING (name, file_name);

CREATE SEARCH INDEX functions_by_word ON functions(repo_token, word_tokens, identifier_tokens) STORING (repo, lang);

CREATE TABLE links (
  target STRING(300) NOT NULL,
  id STRING(40) NOT NULL,
  caller STRING(300),
  kind STRING(32) NOT NULL,
  file STRING(MAX) NOT NULL,
  line INT64 NOT NULL,
  certainty STRING(32) NOT NULL,
) PRIMARY KEY (target, id);

CREATE INDEX links_by_caller ON links(caller);

CREATE PROPERTY GRAPH code_graph
  NODE TABLES (
    functions KEY (id) LABEL Function PROPERTIES (id, repo, path, name, kind, line, users)
  )
  EDGE TABLES (
    links KEY (target, id)
      SOURCE KEY (caller) REFERENCES functions (id)
      DESTINATION KEY (target) REFERENCES functions (id)
      LABEL Uses PROPERTIES (kind, file, line, certainty)
  );

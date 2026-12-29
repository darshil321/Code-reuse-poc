-- Same tables as the SQLite file, for Postgres. Word search uses tsvector. Uncomment the pgvector lines for vectors in the database.
-- create extension if not exists vector;
create table repo(name text primary key, sha text not null, files int, stats jsonb);
create table component(id bigint, repo text references repo(name), sha text, kind text, name text, root text, manifest text, owner text, description text, readme text, used_by int, lang text, primary key(repo,id));
create table symbol(id bigint, repo text references repo(name), sha text, lang text, component_id bigint, path text, line int, end_line int, kind text, name text, parent text, exported int, in_test_dir int, is_test_case int, signature text, doc text, body_hash text, idents text, users int, user_components int, has_test int, changes_30d int, owner text, blob text,
  words tsvector generated always as (setweight(to_tsvector('simple',regexp_replace(coalesce(name,''),'([a-z0-9])([A-Z])','\1 \2','g')),'A')||setweight(to_tsvector('english',left(coalesce(doc,''),4000)),'B')||setweight(to_tsvector('simple',left(coalesce(signature,''),4000)),'C')) stored,
  -- meaning vector(256),
  primary key(repo,id));
create table edge(id bigint, kind text not null, repo text references repo(name), sha text, lang text, src_component bigint, src_file text, src_symbol bigint, dst_symbol bigint, dst_component bigint, how text not null, confidence text not null check(confidence in('exact','resolved','guess')), line int, primary key(repo,id));
create index on symbol using gin(words); create index on symbol(repo,path); create index on symbol(repo,name); create index on edge(repo,dst_symbol); create index on edge(repo,src_symbol);
-- create index on symbol using hnsw(meaning vector_cosine_ops);

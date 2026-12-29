create table if not exists repo(name text primary key, sha text, files int, stats text);
create table if not exists component(id integer primary key, repo text, sha text, kind text, name text, root text, manifest text, owner text, description text, readme text, used_by int, lang text);
create table if not exists symbol(id integer primary key, repo text, sha text, lang text, component_id int, path text, line int, end_line int, kind text, name text, parent text,
  exported int, in_test_dir int, is_test_case int, signature text, doc text, body_hash text, idents text, users int, user_components int, has_test int, changes_30d int, owner text, blob text);
create table if not exists edge(id integer primary key autoincrement, kind text, repo text, sha text, lang text, src_component int, src_file text, src_symbol int, dst_symbol int, dst_component int, how text, confidence text, line int);
create index if not exists symbol_place on symbol(path,name);
create index if not exists edge_target on edge(dst_symbol,kind);
create index if not exists edge_source on edge(src_symbol);
create table if not exists build(id text primary key, made_by text);
pragma user_version=5;

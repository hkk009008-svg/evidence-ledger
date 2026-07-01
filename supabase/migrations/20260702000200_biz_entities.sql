-- migration 2: canonical entities + owner-approved aliases (spec §4.1)
create table biz.channels (
  id         bigint generated always as identity primary key,
  code       text not null unique,          -- short key e.g. 'GS','NS','H&S'
  name_ko    text not null,                 -- 표시명 e.g. 'GS홈쇼핑'
  created_at timestamptz not null default now()
);

create table biz.products (
  id         bigint generated always as identity primary key,
  name_ko    text not null unique,          -- e.g. '알부민 3+3'
  created_at timestamptz not null default now()
);

create table biz.tv_shows (
  id             bigint generated always as identity primary key,
  name_ko        text not null unique,      -- e.g. '잘살면 좋잖아'
  broadcaster_ko text,                      -- 송출사 e.g. '채널A'
  created_at     timestamptz not null default now()
);

create table biz.producers (
  id         bigint generated always as identity primary key,
  name_ko    text not null unique,          -- 제작사 e.g. '488스튜디오'
  created_at timestamptz not null default now()
);

-- every raw spelling ever seen maps to exactly one canonical entity
create table biz.entity_aliases (
  id          bigint generated always as identity primary key,
  entity_type text not null check (entity_type in ('channel','product','tv_show','producer')),
  entity_id   bigint not null,
  alias       text not null,
  source      text not null,                -- 'excel_import' | 'form'
  approved_by text not null,                -- 승인자 (merge checklist sign-off)
  approved_at timestamptz not null default now(),
  unique (entity_type, alias)
);

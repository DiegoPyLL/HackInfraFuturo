-- Barrioscopio en Supabase: copia de la bitácora de consultas, de «¿Te sirvió?» y de los pedidos «aprender a
-- responder» (hif/services/supabase.py). Se corre una vez, en el SQL Editor del proyecto. Se puede volver a correr.
--
-- Todo llega ya sin datos personales: la API les quita RUT, correos, teléfonos y nombres antes de guardar
-- (hif/privacidad.py), y en la nube no va la IP, ni el seudónimo del visitante, ni la sesión.
--
-- RLS encendido y sin políticas: solo la llave secreta (que se salta RLS) lee y escribe. La llave pública
-- (sb_publishable_…) no ve nada, así que un navegador no puede leer estas tablas.

create table if not exists public.consultas (
  id               text primary key,
  inicio           timestamptz,
  fin              timestamptz,
  estado           text,          -- respondida · prensa · sin_respuesta · aclaracion · fuera_de_alcance · error · cortada
  canal            text,          -- web · agente · v1 · mcp · codigo
  origen           text,
  publico          boolean,       -- vino del sitio público
  pregunta         text,
  huella           text,          -- misma pregunta escrita distinto ▸ misma huella
  lugar_pedido     text,
  tipo             text,
  perfil           text,
  lente            text,
  lugar            text,
  comuna           text,
  region           text,
  alcance          text,
  lat              double precision,  -- redondeadas a ~10 m
  lon              double precision,
  respuesta        text,          -- la respuesta escrita, la frase de la prensa o el motivo de no tenerla
  con_respuesta    boolean,
  modelo           text,
  no_sabemos       jsonb,
  aclaracion       text,
  error            text,
  fuentes_ok       integer,
  fuentes_sin_dato integer,
  fuentes_error    integer,
  segundos         real,
  fuentes          jsonb,         -- cada fuente con su estado, tiempo y detalle
  traza            jsonb,         -- los eventos de la consulta (hasta 400; la completa queda en el servidor)
  creado           timestamptz not null default now()
);
create index if not exists consultas_inicio on public.consultas (inicio desc);
create index if not exists consultas_estado on public.consultas (estado, inicio desc);
create index if not exists consultas_comuna on public.consultas (comuna, inicio desc);

create table if not exists public.valoraciones (
  id         text primary key,
  consulta   text,
  cuando     timestamptz,
  util       boolean,             -- «¿Te sirvió?»: sí o no
  comentario text,                -- «¿Qué te faltó?»
  creado     timestamptz not null default now()
);
create index if not exists valoraciones_consulta on public.valoraciones (consulta);

create table if not exists public.mejoras (
  id        text primary key,
  fecha     timestamptz,
  texto     text,
  lugar     text,
  pregunta  text,
  pantalla  text,
  motivo    text,                 -- sugerencia (/mejoras en el chat) · sin_respuesta (botón «Pedir que aprendamos…»)
  consulta  text,                 -- id en public.consultas: su traza dice qué faltó
  estado    text default 'nueva', -- nueva · en_curso · resuelta · descartada (lo cambia el equipo a mano)
  creado    timestamptz not null default now()
);
create index if not exists mejoras_motivo on public.mejoras (motivo, estado, fecha desc);

alter table public.consultas    enable row level security;
alter table public.valoraciones enable row level security;
alter table public.mejoras      enable row level security;

-- Permisos de la API: solo el servidor (rol service_role, el de la llave secreta). En los proyectos nuevos Supabase
-- no los da solo a las tablas creadas por SQL: sin esto, la API responde 403 «permission denied for table».
-- El navegador (roles anon y authenticated, los de la llave pública) queda sin acceso, además de RLS.
revoke all on public.consultas, public.valoraciones, public.mejoras from anon, authenticated;
grant select, insert, update, delete on public.consultas, public.valoraciones, public.mejoras to service_role;

-- Las preguntas que la gente pidió que aprendamos a responder y que siguen pendientes: la más pedida primero, con
-- dónde se preguntó y las consultas (con su traza) para ver qué faltó. Es la lista de trabajo del equipo.
create or replace view public.preguntas_pendientes with (security_invoker = true) as
select
  lower(regexp_replace(coalesce(m.pregunta, m.texto), '[[:space:]]+', ' ', 'g')) as pregunta,
  count(*)                                         as pedidos,
  max(m.fecha)                                     as ultima_vez,
  array_agg(distinct m.lugar) filter (where m.lugar <> '') as lugares,
  array_agg(m.consulta order by m.fecha desc) filter (where m.consulta <> '') as consultas
from public.mejoras m
where m.motivo = 'sin_respuesta' and coalesce(m.estado, 'nueva') = 'nueva'
group by 1
order by pedidos desc, ultima_vez desc;

-- Cómo se respondió, por día: cuántas consultas, cuántas con respuesta escrita, desde la prensa o sin respuesta.
create or replace view public.consultas_por_dia with (security_invoker = true) as
select
  date_trunc('day', inicio) as dia,
  count(*) as consultas,
  count(*) filter (where estado = 'respondida')    as respondidas,
  count(*) filter (where estado = 'prensa')        as desde_la_prensa,
  count(*) filter (where estado = 'sin_respuesta') as sin_respuesta,
  count(*) filter (where estado = 'error')         as con_error,
  round(avg(segundos)::numeric, 1)                 as segundos_promedio
from public.consultas
group by 1
order by 1 desc;

revoke all on public.preguntas_pendientes, public.consultas_por_dia from anon, authenticated;
grant select on public.preguntas_pendientes, public.consultas_por_dia to service_role;

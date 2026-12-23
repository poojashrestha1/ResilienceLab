--
-- PostgreSQL database dump
--

\restrict FaWCY9wFwxHI4CLd2U0G09H6VaGb6vLT3sZbrft51fAYPSkTpw3UbDsXgXy3OBq

-- Dumped from database version 17.12
-- Dumped by pg_dump version 17.12

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: processing_records; Type: TABLE; Schema: public; Owner: resilience
--

CREATE TABLE public.processing_records (
    id bigint NOT NULL,
    worker_hostname text NOT NULL,
    processing_time double precision NOT NULL,
    status text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.processing_records OWNER TO resilience;

--
-- Name: processing_records_id_seq; Type: SEQUENCE; Schema: public; Owner: resilience
--

CREATE SEQUENCE public.processing_records_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.processing_records_id_seq OWNER TO resilience;

--
-- Name: processing_records_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: resilience
--

ALTER SEQUENCE public.processing_records_id_seq OWNED BY public.processing_records.id;


--
-- Name: processing_records id; Type: DEFAULT; Schema: public; Owner: resilience
--

ALTER TABLE ONLY public.processing_records ALTER COLUMN id SET DEFAULT nextval('public.processing_records_id_seq'::regclass);


--
-- Data for Name: processing_records; Type: TABLE DATA; Schema: public; Owner: resilience
--

COPY public.processing_records (id, worker_hostname, processing_time, status, created_at) FROM stdin;
1	b16f6841f3ae	1	processed	2026-12-21 03:20:27.855895+00
2	b16f6841f3ae	2	processed	2026-12-21 03:20:43.690662+00
3	b16f6841f3ae	1	processed	2026-12-21 03:22:49.733406+00
4	b16f6841f3ae	2	processed	2026-12-21 03:23:01.455382+00
5	b16f6841f3ae	7	processed	2026-12-21 03:23:12.034563+00
6	b16f6841f3ae	7	processed	2026-12-21 03:24:44.596067+00
7	b16f6841f3ae	1	processed	2026-12-21 03:24:54.014571+00
8	b16f6841f3ae	1	processed	2026-12-21 21:47:50.272915+00
9	b16f6841f3ae	1	processed	2026-12-22 21:14:50.868863+00
10	b16f6841f3ae	1	processed	2026-12-22 21:14:50.868806+00
11	b16f6841f3ae	1	processed	2026-12-22 21:14:50.870705+00
12	b16f6841f3ae	1	processed	2026-12-22 21:14:50.803449+00
13	b16f6841f3ae	1	processed	2026-12-22 21:14:50.869145+00
14	b16f6841f3ae	1	processed	2026-12-22 21:14:50.873711+00
15	b16f6841f3ae	1	processed	2026-12-22 21:14:50.873734+00
16	b16f6841f3ae	1	processed	2026-12-22 21:14:50.87529+00
17	b16f6841f3ae	1	processed	2026-12-22 21:14:50.87533+00
18	b16f6841f3ae	1	processed	2026-12-22 21:14:50.875372+00
19	b16f6841f3ae	1	processed	2026-12-22 21:16:24.045123+00
20	b16f6841f3ae	1	processed	2026-12-22 21:16:24.044505+00
21	b16f6841f3ae	1	processed	2026-12-22 21:16:24.044178+00
22	b16f6841f3ae	1	processed	2026-12-22 21:16:24.044109+00
23	b16f6841f3ae	1	processed	2026-12-22 21:16:24.04625+00
24	b16f6841f3ae	1	processed	2026-12-22 21:16:24.05352+00
25	b16f6841f3ae	1	processed	2026-12-22 21:16:24.053587+00
26	b16f6841f3ae	1	processed	2026-12-22 21:16:24.05615+00
27	b16f6841f3ae	1	processed	2026-12-22 21:16:24.056286+00
28	b16f6841f3ae	1	processed	2026-12-22 21:16:24.056567+00
\.


--
-- Name: processing_records_id_seq; Type: SEQUENCE SET; Schema: public; Owner: resilience
--

SELECT pg_catalog.setval('public.processing_records_id_seq', 28, true);


--
-- Name: processing_records processing_records_pkey; Type: CONSTRAINT; Schema: public; Owner: resilience
--

ALTER TABLE ONLY public.processing_records
    ADD CONSTRAINT processing_records_pkey PRIMARY KEY (id);


--
-- PostgreSQL database dump complete
--

\unrestrict FaWCY9wFwxHI4CLd2U0G09H6VaGb6vLT3sZbrft51fAYPSkTpw3UbDsXgXy3OBq


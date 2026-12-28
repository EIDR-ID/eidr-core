--
-- PostgreSQL database dump
--

\restrict 5xYbSxhQrSRdZRAdjh1tFbJQhbdTXZL0t0MhE2ddZB5DNb76qypwzxiRb9de8bl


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
-- Name: alternate_list; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alternate_list (
    alternate_list_id integer NOT NULL,
    show_id integer NOT NULL,
    url text NOT NULL,
    dvd_release boolean NOT NULL,
    verbatim_order boolean NOT NULL,
    country_premiere boolean NOT NULL,
    streaming_premiere boolean NOT NULL,
    broadcast_premiere boolean NOT NULL,
    language_premiere boolean NOT NULL,
    language text,
    network_id integer,
    web_channel_id integer,
    row_hash bytea NOT NULL,
    gone_at timestamp with time zone
);


--
-- Name: TABLE alternate_list; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.alternate_list IS 'Which other episode orders exist (DVD, streaming). Not their contents.';


--
-- Name: change; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.change (
    change_id bigint NOT NULL,
    run_id integer NOT NULL,
    show_id integer NOT NULL,
    entity text NOT NULL,
    entity_id bigint NOT NULL,
    action text NOT NULL,
    changed_columns text[],
    CONSTRAINT change_action_check CHECK ((action = ANY (ARRAY['added'::text, 'changed'::text, 'gone'::text, 'returned'::text]))),
    CONSTRAINT change_entity_check CHECK ((entity = ANY (ARRAY['show'::text, 'season'::text, 'episode'::text, 'show_aka'::text, 'alternate_list'::text, 'show_cast'::text])))
);


--
-- Name: TABLE change; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.change IS 'What a daily run did to each row. The full ingest writes none: everything it stores is new.';


--
-- Name: change_change_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.change ALTER COLUMN change_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.change_change_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: episode; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.episode (
    episode_id integer NOT NULL,
    show_id integer NOT NULL,
    url text NOT NULL,
    name text NOT NULL,
    season_number integer,
    number integer,
    type text,
    airdate date,
    airtime text,
    airstamp timestamp with time zone,
    runtime integer,
    row_hash bytea NOT NULL,
    gone_at timestamp with time zone
);


--
-- Name: TABLE episode; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.episode IS 'One row per TVmaze episode or special.';


--
-- Name: COLUMN episode.runtime; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.episode.runtime IS 'Minutes. Can be the show''s time slot, not this episode''s length.';


--
-- Name: network; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.network (
    network_id integer NOT NULL,
    name text NOT NULL,
    country_code text,
    country_name text,
    timezone text,
    official_site text
);


--
-- Name: TABLE network; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.network IS 'Broadcasters. The country is the network''s, not the show''s country of origin.';


--
-- Name: reject; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.reject (
    reject_id bigint NOT NULL,
    run_id integer NOT NULL,
    show_id integer,
    response_id bigint,
    rejected_at timestamp with time zone DEFAULT now() NOT NULL,
    rule text NOT NULL,
    detail text,
    received text
);


--
-- Name: TABLE reject; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.reject IS 'Every answer or row that did not parse or broke a rule, with the rule. Nothing is dropped silently.';


--
-- Name: reject_reject_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.reject ALTER COLUMN reject_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.reject_reject_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: response; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.response (
    response_id bigint NOT NULL,
    show_id integer NOT NULL,
    run_id integer NOT NULL,
    url text NOT NULL,
    fetched_at timestamp with time zone NOT NULL,
    http_status smallint NOT NULL,
    original_sha256 bytea NOT NULL,
    original_bytes integer NOT NULL,
    answer json NOT NULL
);


--
-- Name: TABLE response; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.response IS 'Each version of a show''s answer, all kept (operator, 2026-12-27). original_sha256 and original_bytes describe the bytes as received.';


--
-- Name: COLUMN response.answer; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.response.answer IS 'The answer less every summary and image, and less a cast person''s birthday, deathday, gender and country (operator, 2026-12-27).';


--
-- Name: response_response_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.response ALTER COLUMN response_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.response_response_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: run; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.run (
    run_id integer NOT NULL,
    kind text NOT NULL,
    status text DEFAULT 'running'::text NOT NULL,
    started_at timestamp with time zone DEFAULT now() NOT NULL,
    finished_at timestamp with time zone,
    program_version text NOT NULL,
    shows_listed integer,
    requests_sent integer DEFAULT 0 NOT NULL,
    rate_limited integer DEFAULT 0 NOT NULL,
    shows_added integer DEFAULT 0 NOT NULL,
    shows_changed integer DEFAULT 0 NOT NULL,
    shows_unchanged integer DEFAULT 0 NOT NULL,
    shows_gone integer DEFAULT 0 NOT NULL,
    shows_failed integer DEFAULT 0 NOT NULL,
    rejects integer DEFAULT 0 NOT NULL,
    notes text,
    CONSTRAINT run_kind_check CHECK ((kind = ANY (ARRAY['full'::text, 'daily'::text, 'reparse'::text]))),
    CONSTRAINT run_status_check CHECK ((status = ANY (ARRAY['running'::text, 'finished'::text, 'stopped'::text, 'failed'::text])))
);


--
-- Name: TABLE run; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.run IS 'One row per ingest, daily run or re-parse, with its counts.';


--
-- Name: run_run_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.run ALTER COLUMN run_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.run_run_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: season; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.season (
    season_id integer NOT NULL,
    show_id integer NOT NULL,
    url text NOT NULL,
    number integer NOT NULL,
    name text,
    episode_order integer,
    premiere_date date,
    end_date date,
    network_id integer,
    web_channel_id integer,
    row_hash bytea NOT NULL,
    gone_at timestamp with time zone
);


--
-- Name: TABLE season; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.season IS 'One row per TVmaze season. Numbers can differ from IMDb''s and the registry''s, and can be years.';


--
-- Name: show; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.show (
    show_id integer NOT NULL,
    response_id bigint NOT NULL,
    url text NOT NULL,
    name text NOT NULL,
    type text,
    language text,
    status text,
    runtime integer,
    average_runtime integer,
    premiered date,
    ended date,
    official_site text,
    schedule_time text,
    schedule_days text[],
    network_id integer,
    web_channel_id integer,
    dvd_country_code text,
    imdb_id text,
    thetvdb_id integer,
    tvrage_id integer,
    updated bigint NOT NULL,
    row_hash bytea NOT NULL,
    gone_at timestamp with time zone
);


--
-- Name: TABLE show; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.show IS 'One row per TVmaze show.';


--
-- Name: COLUMN show.runtime; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.show.runtime IS 'Minutes. Often the time slot, not a measured length.';


--
-- Name: show_aka; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.show_aka (
    show_aka_id bigint NOT NULL,
    show_id integer NOT NULL,
    seq integer NOT NULL,
    name text NOT NULL,
    country_code text,
    country_name text,
    gone_at timestamp with time zone
);


--
-- Name: TABLE show_aka; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.show_aka IS 'Alternate titles. TVmaze states a country for each, never a language.';


--
-- Name: show_aka_show_aka_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.show_aka ALTER COLUMN show_aka_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.show_aka_show_aka_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: show_cast; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.show_cast (
    show_cast_id bigint NOT NULL,
    show_id integer NOT NULL,
    seq integer NOT NULL,
    person_id integer NOT NULL,
    person_name text NOT NULL,
    character_id integer,
    character_name text,
    is_self boolean NOT NULL,
    is_voice boolean NOT NULL,
    gone_at timestamp with time zone
);


--
-- Name: TABLE show_cast; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.show_cast IS 'Main cast only. No personal details are stored (operator, 2026-12-27).';


--
-- Name: show_cast_show_cast_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.show_cast ALTER COLUMN show_cast_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.show_cast_show_cast_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: show_list; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.show_list (
    show_id integer NOT NULL,
    listed_updated bigint NOT NULL,
    first_listed_at timestamp with time zone DEFAULT now() NOT NULL,
    gone_at timestamp with time zone,
    state text DEFAULT 'pending'::text NOT NULL,
    last_checked_at timestamp with time zone,
    last_error text,
    CONSTRAINT show_list_state_check CHECK ((state = ANY (ARRAY['pending'::text, 'stored'::text, 'not_found'::text, 'failed'::text, 'rejected'::text])))
);


--
-- Name: TABLE show_list; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.show_list IS 'Every show ID TVmaze has listed, and where the copy stands with it. The checkpoint of a run.';


--
-- Name: web_channel; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.web_channel (
    web_channel_id integer NOT NULL,
    name text NOT NULL,
    country_code text,
    country_name text,
    timezone text,
    official_site text
);


--
-- Name: TABLE web_channel; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.web_channel IS 'Streaming services. The country is the service''s, not the show''s country of origin.';


--
-- Name: alternate_list alternate_list_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alternate_list
    ADD CONSTRAINT alternate_list_pkey PRIMARY KEY (alternate_list_id);


--
-- Name: change change_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.change
    ADD CONSTRAINT change_pkey PRIMARY KEY (change_id);


--
-- Name: episode episode_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.episode
    ADD CONSTRAINT episode_pkey PRIMARY KEY (episode_id);


--
-- Name: network network_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.network
    ADD CONSTRAINT network_pkey PRIMARY KEY (network_id);


--
-- Name: reject reject_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.reject
    ADD CONSTRAINT reject_pkey PRIMARY KEY (reject_id);


--
-- Name: response response_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.response
    ADD CONSTRAINT response_pkey PRIMARY KEY (response_id);


--
-- Name: run run_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.run
    ADD CONSTRAINT run_pkey PRIMARY KEY (run_id);


--
-- Name: season season_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.season
    ADD CONSTRAINT season_pkey PRIMARY KEY (season_id);


--
-- Name: show_aka show_aka_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.show_aka
    ADD CONSTRAINT show_aka_pkey PRIMARY KEY (show_aka_id);


--
-- Name: show_aka show_aka_show_id_name_country_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.show_aka
    ADD CONSTRAINT show_aka_show_id_name_country_code_key UNIQUE NULLS NOT DISTINCT (show_id, name, country_code);


--
-- Name: show_cast show_cast_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.show_cast
    ADD CONSTRAINT show_cast_pkey PRIMARY KEY (show_cast_id);


--
-- Name: show_cast show_cast_show_id_person_id_character_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.show_cast
    ADD CONSTRAINT show_cast_show_id_person_id_character_id_key UNIQUE NULLS NOT DISTINCT (show_id, person_id, character_id);


--
-- Name: show_list show_list_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.show_list
    ADD CONSTRAINT show_list_pkey PRIMARY KEY (show_id);


--
-- Name: show show_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.show
    ADD CONSTRAINT show_pkey PRIMARY KEY (show_id);


--
-- Name: web_channel web_channel_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.web_channel
    ADD CONSTRAINT web_channel_pkey PRIMARY KEY (web_channel_id);


--
-- Name: alternate_list_show_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX alternate_list_show_idx ON public.alternate_list USING btree (show_id);


--
-- Name: change_run_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX change_run_idx ON public.change USING btree (run_id);


--
-- Name: change_show_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX change_show_idx ON public.change USING btree (show_id, run_id);


--
-- Name: episode_show_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX episode_show_idx ON public.episode USING btree (show_id, season_number, number);


--
-- Name: reject_run_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX reject_run_idx ON public.reject USING btree (run_id);


--
-- Name: response_run_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX response_run_idx ON public.response USING btree (run_id);


--
-- Name: response_show_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX response_show_idx ON public.response USING btree (show_id, fetched_at DESC);


--
-- Name: season_show_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX season_show_idx ON public.season USING btree (show_id, number);


--
-- Name: show_cast_person_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX show_cast_person_idx ON public.show_cast USING btree (person_id);


--
-- Name: show_imdb_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX show_imdb_idx ON public.show USING btree (imdb_id) WHERE (imdb_id IS NOT NULL);


--
-- Name: show_list_open_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX show_list_open_idx ON public.show_list USING btree (show_id) WHERE (state = ANY (ARRAY['pending'::text, 'failed'::text]));


--
-- Name: show_thetvdb_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX show_thetvdb_idx ON public.show USING btree (thetvdb_id) WHERE (thetvdb_id IS NOT NULL);


--
-- Name: alternate_list alternate_list_network_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alternate_list
    ADD CONSTRAINT alternate_list_network_id_fkey FOREIGN KEY (network_id) REFERENCES public.network(network_id);


--
-- Name: alternate_list alternate_list_show_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alternate_list
    ADD CONSTRAINT alternate_list_show_id_fkey FOREIGN KEY (show_id) REFERENCES public.show(show_id);


--
-- Name: alternate_list alternate_list_web_channel_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alternate_list
    ADD CONSTRAINT alternate_list_web_channel_id_fkey FOREIGN KEY (web_channel_id) REFERENCES public.web_channel(web_channel_id);


--
-- Name: change change_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.change
    ADD CONSTRAINT change_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.run(run_id);


--
-- Name: change change_show_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.change
    ADD CONSTRAINT change_show_id_fkey FOREIGN KEY (show_id) REFERENCES public.show_list(show_id);


--
-- Name: episode episode_show_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.episode
    ADD CONSTRAINT episode_show_id_fkey FOREIGN KEY (show_id) REFERENCES public.show(show_id);


--
-- Name: reject reject_response_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.reject
    ADD CONSTRAINT reject_response_id_fkey FOREIGN KEY (response_id) REFERENCES public.response(response_id);


--
-- Name: reject reject_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.reject
    ADD CONSTRAINT reject_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.run(run_id);


--
-- Name: response response_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.response
    ADD CONSTRAINT response_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.run(run_id);


--
-- Name: response response_show_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.response
    ADD CONSTRAINT response_show_id_fkey FOREIGN KEY (show_id) REFERENCES public.show_list(show_id);


--
-- Name: season season_network_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.season
    ADD CONSTRAINT season_network_id_fkey FOREIGN KEY (network_id) REFERENCES public.network(network_id);


--
-- Name: season season_show_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.season
    ADD CONSTRAINT season_show_id_fkey FOREIGN KEY (show_id) REFERENCES public.show(show_id);


--
-- Name: season season_web_channel_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.season
    ADD CONSTRAINT season_web_channel_id_fkey FOREIGN KEY (web_channel_id) REFERENCES public.web_channel(web_channel_id);


--
-- Name: show_aka show_aka_show_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.show_aka
    ADD CONSTRAINT show_aka_show_id_fkey FOREIGN KEY (show_id) REFERENCES public.show(show_id);


--
-- Name: show_cast show_cast_show_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.show_cast
    ADD CONSTRAINT show_cast_show_id_fkey FOREIGN KEY (show_id) REFERENCES public.show(show_id);


--
-- Name: show show_network_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.show
    ADD CONSTRAINT show_network_id_fkey FOREIGN KEY (network_id) REFERENCES public.network(network_id);


--
-- Name: show show_response_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.show
    ADD CONSTRAINT show_response_id_fkey FOREIGN KEY (response_id) REFERENCES public.response(response_id);


--
-- Name: show show_show_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.show
    ADD CONSTRAINT show_show_id_fkey FOREIGN KEY (show_id) REFERENCES public.show_list(show_id);


--
-- Name: show show_web_channel_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.show
    ADD CONSTRAINT show_web_channel_id_fkey FOREIGN KEY (web_channel_id) REFERENCES public.web_channel(web_channel_id);


--
-- PostgreSQL database dump complete
--

\unrestrict 5xYbSxhQrSRdZRAdjh1tFbJQhbdTXZL0t0MhE2ddZB5DNb76qypwzxiRb9de8bl

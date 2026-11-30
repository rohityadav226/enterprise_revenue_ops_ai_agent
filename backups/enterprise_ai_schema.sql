--
-- PostgreSQL database dump
--

\restrict qsHyWkgRzeCUSGmQwlJq9jH83Hr503sb1MfI0F9QtvbwmWuzdGWMUjT9zReRiSV

-- Dumped from database version 18.6 (Homebrew)
-- Dumped by pg_dump version 19.0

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
-- Name: accounts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.accounts (
    account_id integer NOT NULL,
    company_name character varying(150) NOT NULL,
    industry character varying(100),
    website character varying(255),
    country character varying(100) NOT NULL,
    account_status character varying(30) NOT NULL,
    owner_id integer,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_accounts_status CHECK (((account_status)::text = ANY ((ARRAY['prospect'::character varying, 'customer'::character varying, 'churned'::character varying, 'inactive'::character varying])::text[])))
);


--
-- Name: accounts_account_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.accounts_account_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: accounts_account_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.accounts_account_id_seq OWNED BY public.accounts.account_id;


--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


--
-- Name: bookings; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.bookings (
    booking_id integer NOT NULL,
    opportunity_id integer NOT NULL,
    recorded_by_id integer NOT NULL,
    contract_value numeric(14,2) NOT NULL,
    currency_code character(3) NOT NULL,
    booked_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_bookings_contract_value CHECK ((contract_value > (0)::numeric))
);


--
-- Name: bookings_booking_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.bookings_booking_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: bookings_booking_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.bookings_booking_id_seq OWNED BY public.bookings.booking_id;


--
-- Name: business_metrics; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.business_metrics (
    metric_id integer NOT NULL,
    period character varying(20) NOT NULL,
    region character varying(20) NOT NULL,
    revenue integer NOT NULL,
    orders integer NOT NULL
);


--
-- Name: business_metrics_metric_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.business_metrics_metric_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: business_metrics_metric_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.business_metrics_metric_id_seq OWNED BY public.business_metrics.metric_id;


--
-- Name: contacts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.contacts (
    contact_id integer NOT NULL,
    account_id integer NOT NULL,
    first_name character varying(80) NOT NULL,
    last_name character varying(80) NOT NULL,
    email character varying(255),
    job_title character varying(100),
    phone character varying(30),
    is_primary boolean NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: contacts_contact_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.contacts_contact_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: contacts_contact_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.contacts_contact_id_seq OWNED BY public.contacts.contact_id;


--
-- Name: customers; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.customers (
    customer_id integer NOT NULL,
    name character varying(100) NOT NULL,
    segment character varying(50) NOT NULL
);


--
-- Name: customers_customer_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.customers_customer_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: customers_customer_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.customers_customer_id_seq OWNED BY public.customers.customer_id;


--
-- Name: legacy_products; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.legacy_products (
    product_id integer CONSTRAINT products_product_id_not_null NOT NULL,
    product_name character varying(100) CONSTRAINT products_product_name_not_null NOT NULL,
    price integer CONSTRAINT products_price_not_null NOT NULL,
    category character varying(50) CONSTRAINT products_category_not_null NOT NULL
);


--
-- Name: legacy_products_product_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.legacy_products_product_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: legacy_products_product_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.legacy_products_product_id_seq OWNED BY public.legacy_products.product_id;


--
-- Name: opportunities; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.opportunities (
    opportunity_id integer NOT NULL,
    account_id integer NOT NULL,
    owner_id integer NOT NULL,
    opportunity_name character varying(150) NOT NULL,
    stage character varying(30) NOT NULL,
    probability_pct numeric(5,2) NOT NULL,
    expected_close_date date NOT NULL,
    currency_code character(3) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    closed_at timestamp with time zone,
    CONSTRAINT ck_opportunities_probability CHECK (((probability_pct >= (0)::numeric) AND (probability_pct <= (100)::numeric))),
    CONSTRAINT ck_opportunities_stage CHECK (((stage)::text = ANY ((ARRAY['qualification'::character varying, 'discovery'::character varying, 'proposal'::character varying, 'negotiation'::character varying, 'closed_won'::character varying, 'closed_lost'::character varying])::text[])))
);


--
-- Name: opportunities_opportunity_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.opportunities_opportunity_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: opportunities_opportunity_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.opportunities_opportunity_id_seq OWNED BY public.opportunities.opportunity_id;


--
-- Name: opportunity_line_items; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.opportunity_line_items (
    line_item_id integer NOT NULL,
    opportunity_id integer NOT NULL,
    product_id integer NOT NULL,
    quantity integer NOT NULL,
    agreed_unit_price numeric(14,2) NOT NULL,
    CONSTRAINT ck_opportunity_items_price CHECK ((agreed_unit_price > (0)::numeric)),
    CONSTRAINT ck_opportunity_items_quantity CHECK ((quantity > 0))
);


--
-- Name: opportunity_line_items_line_item_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.opportunity_line_items_line_item_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: opportunity_line_items_line_item_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.opportunity_line_items_line_item_id_seq OWNED BY public.opportunity_line_items.line_item_id;


--
-- Name: products; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.products (
    product_id integer CONSTRAINT products_product_id_not_null1 NOT NULL,
    sku character varying(50) NOT NULL,
    product_name character varying(150) CONSTRAINT products_product_name_not_null1 NOT NULL,
    description text,
    category character varying(100) CONSTRAINT products_category_not_null1 NOT NULL,
    list_price numeric(14,2) NOT NULL,
    currency_code character(3) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: products_product_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.products_product_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: products_product_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.products_product_id_seq OWNED BY public.products.product_id;


--
-- Name: sales_activities; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sales_activities (
    activity_id integer NOT NULL,
    account_id integer NOT NULL,
    opportunity_id integer,
    contact_id integer,
    owner_id integer NOT NULL,
    activity_type character varying(30) NOT NULL,
    subject character varying(150) NOT NULL,
    notes text,
    activity_status character varying(30) NOT NULL,
    due_at timestamp with time zone,
    completed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_sales_activity_status CHECK (((activity_status)::text = ANY ((ARRAY['planned'::character varying, 'completed'::character varying, 'cancelled'::character varying])::text[]))),
    CONSTRAINT ck_sales_activity_type CHECK (((activity_type)::text = ANY ((ARRAY['call'::character varying, 'email'::character varying, 'meeting'::character varying, 'demo'::character varying, 'task'::character varying])::text[])))
);


--
-- Name: sales_activities_activity_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.sales_activities_activity_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: sales_activities_activity_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.sales_activities_activity_id_seq OWNED BY public.sales_activities.activity_id;


--
-- Name: sales_targets; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sales_targets (
    target_id integer NOT NULL,
    user_id integer NOT NULL,
    period_start date NOT NULL,
    period_end date NOT NULL,
    target_amount numeric(14,2) NOT NULL,
    currency_code character(3) NOT NULL,
    CONSTRAINT ck_sales_target_amount CHECK ((target_amount > (0)::numeric)),
    CONSTRAINT ck_sales_target_period CHECK ((period_end >= period_start))
);


--
-- Name: sales_targets_target_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.sales_targets_target_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: sales_targets_target_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.sales_targets_target_id_seq OWNED BY public.sales_targets.target_id;


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    user_id integer NOT NULL,
    username character varying(50) NOT NULL,
    hashed_password character varying(255) NOT NULL,
    role character varying(30) NOT NULL,
    is_active boolean NOT NULL,
    full_name character varying(100) NOT NULL,
    region character varying(30),
    manager_id integer,
    CONSTRAINT ck_users_role CHECK (((role)::text = ANY ((ARRAY['sales_rep'::character varying, 'sales_manager'::character varying, 'revops_analyst'::character varying, 'executive'::character varying, 'admin'::character varying])::text[])))
);


--
-- Name: users_user_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.users_user_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: users_user_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.users_user_id_seq OWNED BY public.users.user_id;


--
-- Name: accounts account_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts ALTER COLUMN account_id SET DEFAULT nextval('public.accounts_account_id_seq'::regclass);


--
-- Name: bookings booking_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bookings ALTER COLUMN booking_id SET DEFAULT nextval('public.bookings_booking_id_seq'::regclass);


--
-- Name: business_metrics metric_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.business_metrics ALTER COLUMN metric_id SET DEFAULT nextval('public.business_metrics_metric_id_seq'::regclass);


--
-- Name: contacts contact_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.contacts ALTER COLUMN contact_id SET DEFAULT nextval('public.contacts_contact_id_seq'::regclass);


--
-- Name: customers customer_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.customers ALTER COLUMN customer_id SET DEFAULT nextval('public.customers_customer_id_seq'::regclass);


--
-- Name: legacy_products product_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.legacy_products ALTER COLUMN product_id SET DEFAULT nextval('public.legacy_products_product_id_seq'::regclass);


--
-- Name: opportunities opportunity_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.opportunities ALTER COLUMN opportunity_id SET DEFAULT nextval('public.opportunities_opportunity_id_seq'::regclass);


--
-- Name: opportunity_line_items line_item_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.opportunity_line_items ALTER COLUMN line_item_id SET DEFAULT nextval('public.opportunity_line_items_line_item_id_seq'::regclass);


--
-- Name: products product_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.products ALTER COLUMN product_id SET DEFAULT nextval('public.products_product_id_seq'::regclass);


--
-- Name: sales_activities activity_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sales_activities ALTER COLUMN activity_id SET DEFAULT nextval('public.sales_activities_activity_id_seq'::regclass);


--
-- Name: sales_targets target_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sales_targets ALTER COLUMN target_id SET DEFAULT nextval('public.sales_targets_target_id_seq'::regclass);


--
-- Name: users user_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users ALTER COLUMN user_id SET DEFAULT nextval('public.users_user_id_seq'::regclass);


--
-- Name: accounts accounts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts
    ADD CONSTRAINT accounts_pkey PRIMARY KEY (account_id);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: bookings bookings_opportunity_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bookings
    ADD CONSTRAINT bookings_opportunity_id_key UNIQUE (opportunity_id);


--
-- Name: bookings bookings_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bookings
    ADD CONSTRAINT bookings_pkey PRIMARY KEY (booking_id);


--
-- Name: business_metrics business_metrics_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.business_metrics
    ADD CONSTRAINT business_metrics_pkey PRIMARY KEY (metric_id);


--
-- Name: contacts contacts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.contacts
    ADD CONSTRAINT contacts_pkey PRIMARY KEY (contact_id);


--
-- Name: customers customers_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.customers
    ADD CONSTRAINT customers_pkey PRIMARY KEY (customer_id);


--
-- Name: legacy_products legacy_products_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.legacy_products
    ADD CONSTRAINT legacy_products_pkey PRIMARY KEY (product_id);


--
-- Name: opportunities opportunities_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.opportunities
    ADD CONSTRAINT opportunities_pkey PRIMARY KEY (opportunity_id);


--
-- Name: opportunity_line_items opportunity_line_items_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.opportunity_line_items
    ADD CONSTRAINT opportunity_line_items_pkey PRIMARY KEY (line_item_id);


--
-- Name: products products_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.products
    ADD CONSTRAINT products_pkey PRIMARY KEY (product_id);


--
-- Name: sales_activities sales_activities_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sales_activities
    ADD CONSTRAINT sales_activities_pkey PRIMARY KEY (activity_id);


--
-- Name: sales_targets sales_targets_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sales_targets
    ADD CONSTRAINT sales_targets_pkey PRIMARY KEY (target_id);


--
-- Name: contacts uq_contacts_account_email; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.contacts
    ADD CONSTRAINT uq_contacts_account_email UNIQUE (account_id, email);


--
-- Name: opportunity_line_items uq_opportunity_product; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.opportunity_line_items
    ADD CONSTRAINT uq_opportunity_product UNIQUE (opportunity_id, product_id);


--
-- Name: products uq_products_sku; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.products
    ADD CONSTRAINT uq_products_sku UNIQUE (sku);


--
-- Name: sales_targets uq_sales_target_user_period; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sales_targets
    ADD CONSTRAINT uq_sales_target_user_period UNIQUE (user_id, period_start, period_end);


--
-- Name: users uq_users_username; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT uq_users_username UNIQUE (username);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (user_id);


--
-- Name: ix_accounts_company_name; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_accounts_company_name ON public.accounts USING btree (company_name);


--
-- Name: ix_accounts_owner_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_accounts_owner_id ON public.accounts USING btree (owner_id);


--
-- Name: ix_bookings_booked_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_bookings_booked_at ON public.bookings USING btree (booked_at);


--
-- Name: ix_contacts_account_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_contacts_account_id ON public.contacts USING btree (account_id);


--
-- Name: ix_opportunities_owner_stage; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_opportunities_owner_stage ON public.opportunities USING btree (owner_id, stage);


--
-- Name: ix_opportunities_stage_close_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_opportunities_stage_close_date ON public.opportunities USING btree (stage, expected_close_date);


--
-- Name: ix_opportunity_items_product_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_opportunity_items_product_id ON public.opportunity_line_items USING btree (product_id);


--
-- Name: ix_sales_activities_account_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_sales_activities_account_id ON public.sales_activities USING btree (account_id);


--
-- Name: ix_sales_activities_owner_due; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_sales_activities_owner_due ON public.sales_activities USING btree (owner_id, due_at);


--
-- Name: ix_sales_targets_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_sales_targets_user_id ON public.sales_targets USING btree (user_id);


--
-- Name: ix_users_manager_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_users_manager_id ON public.users USING btree (manager_id);


--
-- Name: accounts accounts_owner_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts
    ADD CONSTRAINT accounts_owner_id_fkey FOREIGN KEY (owner_id) REFERENCES public.users(user_id) ON DELETE SET NULL;


--
-- Name: bookings bookings_opportunity_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bookings
    ADD CONSTRAINT bookings_opportunity_id_fkey FOREIGN KEY (opportunity_id) REFERENCES public.opportunities(opportunity_id) ON DELETE RESTRICT;


--
-- Name: bookings bookings_recorded_by_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bookings
    ADD CONSTRAINT bookings_recorded_by_id_fkey FOREIGN KEY (recorded_by_id) REFERENCES public.users(user_id) ON DELETE RESTRICT;


--
-- Name: contacts contacts_account_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.contacts
    ADD CONSTRAINT contacts_account_id_fkey FOREIGN KEY (account_id) REFERENCES public.accounts(account_id) ON DELETE RESTRICT;


--
-- Name: users fk_users_manager_id_users; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT fk_users_manager_id_users FOREIGN KEY (manager_id) REFERENCES public.users(user_id) ON DELETE SET NULL;


--
-- Name: opportunities opportunities_account_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.opportunities
    ADD CONSTRAINT opportunities_account_id_fkey FOREIGN KEY (account_id) REFERENCES public.accounts(account_id) ON DELETE RESTRICT;


--
-- Name: opportunities opportunities_owner_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.opportunities
    ADD CONSTRAINT opportunities_owner_id_fkey FOREIGN KEY (owner_id) REFERENCES public.users(user_id) ON DELETE RESTRICT;


--
-- Name: opportunity_line_items opportunity_line_items_opportunity_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.opportunity_line_items
    ADD CONSTRAINT opportunity_line_items_opportunity_id_fkey FOREIGN KEY (opportunity_id) REFERENCES public.opportunities(opportunity_id) ON DELETE CASCADE;


--
-- Name: opportunity_line_items opportunity_line_items_product_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.opportunity_line_items
    ADD CONSTRAINT opportunity_line_items_product_id_fkey FOREIGN KEY (product_id) REFERENCES public.products(product_id) ON DELETE RESTRICT;


--
-- Name: sales_activities sales_activities_account_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sales_activities
    ADD CONSTRAINT sales_activities_account_id_fkey FOREIGN KEY (account_id) REFERENCES public.accounts(account_id) ON DELETE RESTRICT;


--
-- Name: sales_activities sales_activities_contact_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sales_activities
    ADD CONSTRAINT sales_activities_contact_id_fkey FOREIGN KEY (contact_id) REFERENCES public.contacts(contact_id) ON DELETE SET NULL;


--
-- Name: sales_activities sales_activities_opportunity_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sales_activities
    ADD CONSTRAINT sales_activities_opportunity_id_fkey FOREIGN KEY (opportunity_id) REFERENCES public.opportunities(opportunity_id) ON DELETE SET NULL;


--
-- Name: sales_activities sales_activities_owner_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sales_activities
    ADD CONSTRAINT sales_activities_owner_id_fkey FOREIGN KEY (owner_id) REFERENCES public.users(user_id) ON DELETE RESTRICT;


--
-- Name: sales_targets sales_targets_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sales_targets
    ADD CONSTRAINT sales_targets_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(user_id) ON DELETE RESTRICT;


--
-- PostgreSQL database dump complete
--

\unrestrict qsHyWkgRzeCUSGmQwlJq9jH83Hr503sb1MfI0F9QtvbwmWuzdGWMUjT9zReRiSV


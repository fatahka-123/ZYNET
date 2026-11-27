-- Standard FreeRADIUS 3.x PostgreSQL schema (tables the Zynet backend and FreeRADIUS share).
CREATE TABLE IF NOT EXISTS radcheck (id serial PRIMARY KEY, username text NOT NULL DEFAULT '',
  attribute text NOT NULL DEFAULT '', op varchar(2) NOT NULL DEFAULT '==', value text NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS radcheck_username ON radcheck (username, attribute);
CREATE TABLE IF NOT EXISTS radreply (id serial PRIMARY KEY, username text NOT NULL DEFAULT '',
  attribute text NOT NULL DEFAULT '', op varchar(2) NOT NULL DEFAULT '=', value text NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS radreply_username ON radreply (username, attribute);
CREATE TABLE IF NOT EXISTS radgroupcheck (id serial PRIMARY KEY, groupname text NOT NULL DEFAULT '',
  attribute text NOT NULL DEFAULT '', op varchar(2) NOT NULL DEFAULT '==', value text NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS radgroupreply (id serial PRIMARY KEY, groupname text NOT NULL DEFAULT '',
  attribute text NOT NULL DEFAULT '', op varchar(2) NOT NULL DEFAULT '=', value text NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS radusergroup (id serial PRIMARY KEY, username text NOT NULL DEFAULT '',
  groupname text NOT NULL DEFAULT '', priority integer NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS radacct (
  radacctid bigserial PRIMARY KEY, acctsessionid text NOT NULL, acctuniqueid text NOT NULL UNIQUE,
  username text, realm text, nasipaddress inet NOT NULL, nasportid text, nasporttype text,
  acctstarttime timestamp with time zone, acctupdatetime timestamp with time zone, acctstoptime timestamp with time zone,
  acctinterval bigint, acctsessiontime bigint, acctauthentic text, connectinfo_start text, connectinfo_stop text,
  acctinputoctets bigint, acctoutputoctets bigint, calledstationid text, callingstationid text,
  acctterminatecause text, servicetype text, framedprotocol text, framedipaddress inet,
  framedipv6address inet, framedipv6prefix inet, framedinterfaceid text, delegatedipv6prefix inet, class text);
CREATE INDEX IF NOT EXISTS radacct_active ON radacct (acctstoptime, nasipaddress, acctstarttime);
CREATE INDEX IF NOT EXISTS radacct_user ON radacct (username, acctstarttime);
CREATE TABLE IF NOT EXISTS radpostauth (id bigserial PRIMARY KEY, username text NOT NULL, pass text, reply text,
  calledstationid text, callingstationid text, authdate timestamp with time zone NOT NULL DEFAULT now(), class text);
CREATE TABLE IF NOT EXISTS nas (id serial PRIMARY KEY, nasname text NOT NULL, shortname text NOT NULL,
  type text NOT NULL DEFAULT 'other', ports integer, secret text NOT NULL, server text, community text,
  description text);

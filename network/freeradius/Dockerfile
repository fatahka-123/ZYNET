# FreeRADIUS 3.2 with PostgreSQL. The Zynet backend writes radcheck/radreply; MikroTik asks here.
FROM freeradius/freeradius-server:latest-3.2-alpine
COPY clients.conf /etc/raddb/clients.conf
COPY sql /etc/raddb/mods-available/sql
RUN ln -sf ../mods-available/sql /etc/raddb/mods-enabled/sql \
 && sed -i 's/^\([[:space:]]*\)-sql$/\1sql/' /etc/raddb/sites-available/default \
 && sed -i 's/^\([[:space:]]*\)-sql$/\1sql/' /etc/raddb/sites-available/inner-tunnel
EXPOSE 1812/udp 1813/udp
CMD ["radiusd", "-f", "-l", "stdout"]

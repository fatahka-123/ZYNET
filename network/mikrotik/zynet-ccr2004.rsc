# =====================================================================================
#  ZYNET core router: MikroTik CCR2004-1G-12S+2XS (RouterOS v7)
#  "Beyond Connection"
#
#  PORT PLAN
#    ether1          1G copper  -> Starlink (WAN1). Use the Starlink Ethernet adapter / bypass mode.
#    sfp-sfpplus1    10G        -> Distribution switch trunk (VLANs 10/20/30/99). Needs an SFP+ module
#                                  (fibre, or S+RJ10 copper module for a copper switch).
#    sfp-sfpplus2    10G        -> Optional 2nd Starlink (WAN2) via S+RJ10 copper module (failover).
#    sfp-sfpplus3-12 10G        -> Spare: more sectors / switches as coverage grows.
#    sfp28-1, sfp28-2 25G       -> Future fibre backbone.
#
#  VLANs (on the trunk)
#    10  Management (APs, switches)     10.10.0.0/24
#    20  Home subscribers - PPPoE       PPPoE pool 100.64.0.0/16 (CGNAT range, behind Starlink)
#    30  Public hotspot                 10.30.0.0/22
#    99  Infrastructure / backhaul      10.99.0.0/24
#
#  BEFORE IMPORTING: replace every CHANGE_ME value. Import on a fresh router with:
#    /system reset-configuration no-defaults=yes skip-backup=no
#    then upload this file and:  /import file-name=zynet-ccr2004.rsc
#  Always keep console/serial or MAC-Winbox access while testing.
# =====================================================================================

:local radiusSecret "CHANGE_ME_RADIUS_SECRET"
:local wgPrivateKey "CHANGE_ME_ROUTER_WG_PRIVATE_KEY"
:local wgServerPublicKey "CHANGE_ME_SERVER_WG_PUBLIC_KEY"
:local wgServerEndpoint "CHANGE_ME_SERVER_PUBLIC_IP"

/system identity set name="zynet-core-01"
/system clock set time-zone-name=Africa/Nairobi
/system ntp client set enabled=yes
/system ntp client servers add address=time.cloudflare.com

# ---------- Interfaces: one core, many downstream routers ----------
# PORT ROLES (change to suit; every SFP+ port needs a module, e.g. S+RJ10 for copper):
#   TRUNK  sfp-sfpplus1,3,4,5  VLANs 10/20/30/99 tagged -> downstream MikroTik routers, tower routers,
#                              managed switches. Use zynet-downstream-router.rsc on each.
#   PPPoE  sfp-sfpplus6,7,8,9  VLAN 20 untagged -> any plain router, AP or unmanaged switch whose
#                              customers dial PPPoE (no VLAN setup needed on that device)
#   HOTSPOT sfp-sfpplus10      VLAN 30 untagged -> a hotspot AP or router in AP/bridge mode
#   MGMT   sfp-sfpplus11       VLAN 10 untagged -> your laptop / office
#   spare  sfp-sfpplus12, sfp28-1, sfp28-2
# All customer logins (PPPoE + hotspot), speeds, data limits and billing stay on THIS router + RADIUS,
# so adding a router downstream needs no billing changes: plug it in, run the template, add it as a Site.
/interface ethernet set [find default-name=ether1] comment="WAN1 Starlink"
/interface ethernet set [find default-name=sfp-sfpplus2] comment="WAN2 Starlink #2 (optional)"
:foreach p in={"sfp-sfpplus1";"sfp-sfpplus3";"sfp-sfpplus4";"sfp-sfpplus5"} do={ /interface ethernet set [find default-name=$p] comment="TRUNK to downstream router/switch" }
:foreach p in={"sfp-sfpplus6";"sfp-sfpplus7";"sfp-sfpplus8";"sfp-sfpplus9"} do={ /interface ethernet set [find default-name=$p] comment="PPPoE access (VLAN 20 untagged)" }
/interface ethernet set [find default-name=sfp-sfpplus10] comment="Hotspot access (VLAN 30 untagged)"
/interface ethernet set [find default-name=sfp-sfpplus11] comment="Management access (VLAN 10 untagged)"

/interface bridge add name=br-trunk vlan-filtering=no protocol-mode=rstp comment="Zynet VLAN bridge"
/interface bridge port
add bridge=br-trunk interface=sfp-sfpplus1 frame-types=admit-only-vlan-tagged comment=trunk
add bridge=br-trunk interface=sfp-sfpplus3 frame-types=admit-only-vlan-tagged comment=trunk
add bridge=br-trunk interface=sfp-sfpplus4 frame-types=admit-only-vlan-tagged comment=trunk
add bridge=br-trunk interface=sfp-sfpplus5 frame-types=admit-only-vlan-tagged comment=trunk
add bridge=br-trunk interface=sfp-sfpplus6 pvid=20 frame-types=admit-only-untagged-and-priority-tagged horizon=1 comment=pppoe
add bridge=br-trunk interface=sfp-sfpplus7 pvid=20 frame-types=admit-only-untagged-and-priority-tagged horizon=1 comment=pppoe
add bridge=br-trunk interface=sfp-sfpplus8 pvid=20 frame-types=admit-only-untagged-and-priority-tagged horizon=1 comment=pppoe
add bridge=br-trunk interface=sfp-sfpplus9 pvid=20 frame-types=admit-only-untagged-and-priority-tagged horizon=1 comment=pppoe
add bridge=br-trunk interface=sfp-sfpplus10 pvid=30 frame-types=admit-only-untagged-and-priority-tagged comment=hotspot
add bridge=br-trunk interface=sfp-sfpplus11 pvid=10 frame-types=admit-only-untagged-and-priority-tagged comment=mgmt
# horizon=1 on PPPoE ports: devices on different PPPoE ports can't talk to each other directly.

/interface bridge vlan
add bridge=br-trunk vlan-ids=10 tagged=br-trunk,sfp-sfpplus1,sfp-sfpplus3,sfp-sfpplus4,sfp-sfpplus5 untagged=sfp-sfpplus11
add bridge=br-trunk vlan-ids=20 tagged=br-trunk,sfp-sfpplus1,sfp-sfpplus3,sfp-sfpplus4,sfp-sfpplus5 untagged=sfp-sfpplus6,sfp-sfpplus7,sfp-sfpplus8,sfp-sfpplus9
add bridge=br-trunk vlan-ids=30 tagged=br-trunk,sfp-sfpplus1,sfp-sfpplus3,sfp-sfpplus4,sfp-sfpplus5 untagged=sfp-sfpplus10
add bridge=br-trunk vlan-ids=99 tagged=br-trunk,sfp-sfpplus1,sfp-sfpplus3,sfp-sfpplus4,sfp-sfpplus5

/interface vlan
add name=vlan10-mgmt    vlan-id=10 interface=br-trunk
add name=vlan20-pppoe   vlan-id=20 interface=br-trunk
add name=vlan30-hotspot vlan-id=30 interface=br-trunk
add name=vlan99-infra   vlan-id=99 interface=br-trunk

/interface list
add name=WAN
add name=LAN
add name=MGMT
/interface list member
add list=WAN interface=ether1
add list=WAN interface=sfp-sfpplus2
add list=LAN interface=vlan20-pppoe
add list=LAN interface=vlan30-hotspot
add list=MGMT interface=vlan10-mgmt
add list=MGMT interface=vlan99-infra

# Turn VLAN filtering on last (keep a serial/console or sfp-sfpplus11 connection while you do this).
/interface bridge set br-trunk frame-types=admit-only-vlan-tagged vlan-filtering=yes

# ---------- WAN: Starlink (DHCP) with failover to WAN2 ----------
/ip dhcp-client
add interface=ether1 add-default-route=yes default-route-distance=1 use-peer-dns=no comment="Starlink 1"
add interface=sfp-sfpplus2 add-default-route=yes default-route-distance=2 use-peer-dns=no comment="Starlink 2 (failover)" disabled=yes
# For load sharing across two Starlinks, add PCC mangle rules later (each download still uses one link).

/ip dns set servers=1.1.1.1,8.8.8.8 allow-remote-requests=yes cache-size=8192KiB

# ---------- Addressing ----------
/ip address
add address=10.10.0.1/24 interface=vlan10-mgmt
add address=10.30.0.1/22 interface=vlan30-hotspot
add address=10.99.0.1/24 interface=vlan99-infra

/ip pool
add name=pool-pppoe ranges=100.64.0.10-100.64.255.250
add name=pool-hotspot ranges=10.30.0.10-10.30.3.250
add name=pool-mgmt ranges=10.10.0.100-10.10.0.250
add name=pool-infra ranges=10.99.0.50-10.99.0.250

/ip dhcp-server
add name=dhcp-mgmt interface=vlan10-mgmt address-pool=pool-mgmt lease-time=1d
add name=dhcp-infra interface=vlan99-infra address-pool=pool-infra lease-time=1d comment="downstream routers get their management IP here"
/ip dhcp-server network
add address=10.10.0.0/24 gateway=10.10.0.1 dns-server=10.10.0.1
add address=10.99.0.0/24 gateway=10.99.0.1 dns-server=10.99.0.1
add address=10.30.0.0/22 gateway=10.30.0.1 dns-server=10.30.0.1

# ---------- WireGuard tunnel to the Zynet cloud (backend + FreeRADIUS) ----------
/interface wireguard add name=wg-zynet listen-port=13231 private-key=$wgPrivateKey mtu=1420
/interface wireguard peers add interface=wg-zynet public-key=$wgServerPublicKey endpoint-address=$wgServerEndpoint \
    endpoint-port=51820 allowed-address=10.255.0.0/24 persistent-keepalive=25s comment="Zynet cloud"
/ip address add address=10.255.0.1/24 interface=wg-zynet
/interface list member add list=MGMT interface=wg-zynet

# ---------- RADIUS (FreeRADIUS at 10.255.0.2 over WireGuard) ----------
/radius add service=ppp,hotspot address=10.255.0.2 secret=$radiusSecret src-address=10.255.0.1 timeout=3s \
    comment="Zynet FreeRADIUS"
# Accept CoA / Disconnect from the backend: live speed changes, upgrades, cut-offs.
/radius incoming set accept=yes port=3799

# ---------- PPPoE for home subscribers ----------
/ppp profile add name=zynet-pppoe local-address=100.64.0.1 remote-address=pool-pppoe dns-server=100.64.0.1 \
    use-encryption=no only-one=yes change-tcp-mss=yes comment="Speed comes from RADIUS Mikrotik-Rate-Limit"
/ppp aaa set use-radius=yes accounting=yes interim-update=5m
/interface pppoe-server server add service-name=zynet interface=vlan20-pppoe default-profile=zynet-pppoe \
    authentication=pap,chap,mschap2 one-session-per-host=yes max-mtu=1480 max-mru=1480 disabled=no

# ---------- Public hotspot ----------
/ip hotspot profile add name=zynet-hotspot hotspot-address=10.30.0.1 dns-name=wifi.zynet.co.ke html-directory=hotspot \
    login-by=http-pap,mac-cookie use-radius=yes radius-accounting=yes radius-interim-update=5m
# One device per code: shared-users=1 here, plus Simultaneous-Use=1 and Calling-Station-Id (the device MAC)
# locked in RADIUS by the backend. Data packages end automatically via Mikrotik-Total-Limit from RADIUS.
/ip hotspot user profile set [find default=yes] shared-users=1 keepalive-timeout=5m status-autorefresh=1m
/ip hotspot add name=zynet-hotspot interface=vlan30-hotspot address-pool=pool-hotspot profile=zynet-hotspot disabled=no
# Let people reach the payment portal and M-Pesa before they log in:
/ip hotspot walled-garden
add dst-host=zynet.co.ke
add dst-host=*.zynet.co.ke
add dst-host=fonts.gstatic.com
add dst-host=wifi.zynet.co.ke
/ip hotspot walled-garden ip
add dst-address=10.255.0.0/24 action=accept comment="Zynet cloud over VPN"

# ---------- Safe browsing (family filter) ----------
# RADIUS puts subscribers who switch it on into the "safe-browsing" address list; their DNS goes to a filtered resolver.
/ip firewall nat
add chain=dstnat src-address-list=safe-browsing protocol=udp dst-port=53 action=dst-nat to-addresses=1.1.1.3 comment="Safe browsing DNS"
add chain=dstnat src-address-list=safe-browsing protocol=tcp dst-port=53 action=dst-nat to-addresses=1.1.1.3

# ---------- NAT to Starlink ----------
/ip firewall nat add chain=srcnat out-interface-list=WAN action=masquerade comment="Customers -> Starlink"

# ---------- Firewall: protect the router ----------
/ip firewall filter
add chain=input action=accept connection-state=established,related,untracked comment="allow established"
add chain=input action=drop connection-state=invalid
add chain=input action=accept protocol=icmp limit=50,10:packet
add chain=input action=accept protocol=udp dst-port=13231 in-interface-list=WAN comment="WireGuard"
add chain=input action=accept protocol=udp src-address=10.255.0.2 dst-port=3799 comment="RADIUS CoA from backend"
add chain=input action=accept in-interface-list=MGMT comment="management VLANs + VPN only"
add chain=input action=accept in-interface-list=LAN protocol=udp dst-port=53,67,68
add chain=input action=accept in-interface-list=LAN protocol=tcp dst-port=53,64872-64875
add chain=input action=drop comment="drop everything else to the router (no Winbox/SSH from customers or internet)"
add chain=forward action=fasttrack-connection connection-state=established,related hw-offload=yes \
    in-interface-list=MGMT comment="fasttrack only management (customer traffic must pass queues)"
add chain=forward action=accept connection-state=established,related,untracked
add chain=forward action=drop connection-state=invalid
add chain=forward action=drop in-interface-list=LAN out-interface-list=MGMT comment="customers cannot reach management"
add chain=forward action=drop in-interface-list=LAN out-interface-list=LAN comment="customer isolation"
add chain=forward action=accept in-interface-list=LAN out-interface-list=WAN
add chain=forward action=accept in-interface-list=MGMT
add chain=forward action=drop comment="drop the rest"

# Block DNS amplification from the internet
/ip firewall raw add chain=prerouting in-interface-list=WAN protocol=udp dst-port=53 action=drop

# ---------- Harden services ----------
/ip service
set telnet disabled=yes
set ftp disabled=yes
set www disabled=yes
set api disabled=yes
set api-ssl address=10.255.0.0/24 certificate=none disabled=yes comment="enable with a certificate for backend monitoring"
set ssh address=10.10.0.0/24,10.255.0.0/24
set winbox address=10.10.0.0/24,10.255.0.0/24
set www-ssl disabled=yes
/ip neighbor discovery-settings set discover-interface-list=MGMT
/tool mac-server set allowed-interface-list=MGMT
/tool mac-server mac-winbox set allowed-interface-list=MGMT
/ip ssh set strong-crypto=yes
/user set admin disabled=no comment="CREATE a named admin user, then disable 'admin'"

# ---------- Monitoring ----------
/snmp set enabled=yes contact="noc@zynet.co.ke" location="Zynet core"
/snmp community set [find default=yes] addresses=10.255.0.0/24 name=CHANGE_ME_SNMP

# ---------- Heartbeat to Zynet backend (every minute) ----------
# Powers: automatic outage detection, Network Doctor, status page, capacity planner.
# Upload zynet-heartbeat.rsc (token set inside) to Files first.
/system script add name=zynet-heartbeat policy=read,write,test source=[/file get zynet-heartbeat.rsc contents]
/system scheduler add name=zynet-heartbeat interval=1m on-event="/system script run zynet-heartbeat" start-time=startup

# ---------- Daily config backup ----------
/system scheduler add name=daily-backup interval=1d start-time=03:30:00 \
    on-event="/export file=zynet-core-backup; /system backup save name=zynet-core-backup encryption=aes-sha256 password=CHANGE_ME_BACKUP"

:log info "Zynet core configuration applied"

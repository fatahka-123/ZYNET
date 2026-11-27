# =====================================================================================
#  ZYNET downstream router (tower / building / area router) - RouterOS v7
#  For any MikroTik connected to a TRUNK port of the core CCR2004 (sfp-sfpplus1/3/4/5).
#  Examples: RB5009, hEX, hAP ax, CRS switch at a tower.
#
#  This router is a smart VLAN switch: it carries customers to the core, where all logins,
#  speeds, data limits and billing happen. No PPPoE server, no NAT, no RADIUS needed here.
#
#  PORTS (adjust names to your model):
#    ether1          uplink to the core (VLANs 10/20/30/99 tagged)
#    ether2-ether4   home customers: CPEs / sector APs / customer routers (VLAN 20 untagged, they dial PPPoE)
#    ether5          a hotspot access point (VLAN 30 untagged)
#  Set the values below, then on a reset router (no-defaults): /import file-name=zynet-downstream-router.rsc
# =====================================================================================
:local siteName "CHANGE_ME_TOWER_NAME"

/system identity set name=("zynet-" . $siteName)
/system clock set time-zone-name=Africa/Nairobi

/interface bridge add name=br-zynet vlan-filtering=no protocol-mode=rstp
/interface bridge port
add bridge=br-zynet interface=ether1 frame-types=admit-only-vlan-tagged comment="uplink to core"
add bridge=br-zynet interface=ether2 pvid=20 frame-types=admit-only-untagged-and-priority-tagged horizon=1 comment="customers (PPPoE)"
add bridge=br-zynet interface=ether3 pvid=20 frame-types=admit-only-untagged-and-priority-tagged horizon=1 comment="customers (PPPoE)"
add bridge=br-zynet interface=ether4 pvid=20 frame-types=admit-only-untagged-and-priority-tagged horizon=1 comment="customers (PPPoE)"
add bridge=br-zynet interface=ether5 pvid=30 frame-types=admit-only-untagged-and-priority-tagged comment="hotspot AP"

/interface bridge vlan
add bridge=br-zynet vlan-ids=20 tagged=ether1 untagged=ether2,ether3,ether4
add bridge=br-zynet vlan-ids=30 tagged=ether1 untagged=ether5
add bridge=br-zynet vlan-ids=99 tagged=br-zynet,ether1
add bridge=br-zynet vlan-ids=10 tagged=ether1

# Management address from the core's infrastructure VLAN (10.99.0.x).
/interface vlan add name=vlan99-infra vlan-id=99 interface=br-zynet
/ip dhcp-client add interface=vlan99-infra add-default-route=yes use-peer-dns=yes comment="management via core"

# Lock down: managed only from Zynet's management networks.
/ip service
set telnet disabled=yes
set ftp disabled=yes
set www disabled=yes
set api disabled=yes
set api-ssl disabled=yes
set ssh address=10.10.0.0/24,10.99.0.0/24,10.255.0.0/24
set winbox address=10.10.0.0/24,10.99.0.0/24,10.255.0.0/24
/ip neighbor discovery-settings set discover-interface-list=none
/tool mac-server set allowed-interface-list=none
/tool mac-server mac-winbox set allowed-interface-list=none
/ip firewall filter
add chain=input action=accept connection-state=established,related
add chain=input action=accept in-interface=vlan99-infra
add chain=input action=drop comment="nothing else may reach this router"

/system ntp client set enabled=yes
/system ntp client servers add address=10.99.0.1

# Heartbeat: add this router as a Site in the admin dashboard (Network & outages), copy its token
# into zynet-heartbeat.rsc, upload it, then run these two lines. The dashboard then shows this tower
# online/offline, and an outage here notifies only the customers behind it.
# /system script add name=zynet-heartbeat policy=read,write,test source=[/file get zynet-heartbeat.rsc contents]
# /system scheduler add name=zynet-heartbeat interval=1m on-event="/system script run zynet-heartbeat" start-time=startup

/interface bridge set br-zynet frame-types=admit-only-vlan-tagged vlan-filtering=yes
:log info ("Zynet downstream router ready: " . $siteName)

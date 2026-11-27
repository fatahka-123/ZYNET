# Zynet heartbeat: reports link quality and load to the backend every minute.
# Installed by zynet-ccr2004.rsc as the script "zynet-heartbeat". Set the token below.
:local token "CHANGE_ME_SITE_HEARTBEAT_TOKEN"
# The port whose traffic shows this site's load: ether1 on the core (Starlink) and on downstream routers (uplink).
:local uplink "ether1"
:local lat 0
:local loss 100
:do {
  :local p [/tool flood-ping 1.1.1.1 count=10 interval=100ms as-value]
  :set lat ($p->"avg-rtt")
  :set loss ((10 - ($p->"received")) * 10)
} on-error={ :log warning "zynet-heartbeat: ping failed" }
:local t [/interface monitor-traffic $uplink once as-value]
:local load (($t->"rx-bits-per-second") / 1000000)
:local up [/system resource get uptime]
:local body ("{\"latency_ms\":" . $lat . ",\"packet_loss_pct\":" . $loss . ",\"load_mbps\":" . $load . ",\"uptime\":\"" . $up . "\"}")
:do {
  /tool fetch url="https://api.zynet.co.ke/api/network/heartbeat/" http-method=post http-data=$body \
    http-header-field=("Content-Type: application/json,X-Site-Token: " . $token) output=none check-certificate=yes
} on-error={ :log warning "zynet-heartbeat: backend unreachable" }

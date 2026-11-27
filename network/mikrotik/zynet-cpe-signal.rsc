# Zynet: report every customer outdoor unit's signal from a MikroTik tower access point (sector), every 2 minutes.
# The admin's "Customer routers" page then shows weak signals and alerts before customers notice.
# Put this on each tower AP (not the CCR2004). Use the same site token as that tower's heartbeat.
# Works with the classic wireless package (/interface wireless) and RouterOS 7 wifi (/interface wifi).

/system script add name=zynet-cpe-signal policy=read,test source={
:local token "CHANGE_ME_SITE_HEARTBEAT_TOKEN"
:local url "https://zynet.co.ke/api/network/cpe-signal/"
:local rows ""
:do {
  :foreach r in=[/interface wireless registration-table find] do={
    :local mac [/interface wireless registration-table get $r mac-address]
    :local sig [/interface wireless registration-table get $r signal-strength]
    :local ccq [/interface wireless registration-table get $r tx-ccq]
    :if ([:len $rows] > 0) do={ :set rows ($rows . ",") }
    :set rows ($rows . "{\"mac\":\"" . $mac . "\",\"signal\":\"" . $sig . "\",\"ccq\":\"" . $ccq . "\"}")
  }
} on-error={}
:do {
  :foreach r in=[/interface wifi registration-table find] do={
    :local mac [/interface wifi registration-table get $r mac-address]
    :local sig [/interface wifi registration-table get $r signal]
    :if ([:len $rows] > 0) do={ :set rows ($rows . ",") }
    :set rows ($rows . "{\"mac\":\"" . $mac . "\",\"signal\":\"" . $sig . "\"}")
  }
} on-error={}
:if ([:len $rows] = 0) do={ :return }
:do {
  /tool fetch url=$url http-method=post http-data=("{\"clients\":[" . $rows . "]}") \
    http-header-field=("Content-Type: application/json,X-Site-Token: " . $token) output=none check-certificate=yes
} on-error={ :log warning "zynet-cpe-signal: backend unreachable" }
}

/system scheduler add name=zynet-cpe-signal interval=2m on-event=zynet-cpe-signal start-time=startup

from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.accounts import reset as rs
from apps.agents import views as ag
from apps.staff import views_more as stm
from apps.channels import views as ch
from apps.customers import views as c
from apps.customers import views_more as cm
from apps.network import views as nw
from apps.operations import views as op
from apps.payments import views as p
from apps.staff import views as st
from apps.support import views as s

admin.site.site_header = "Zynet Admin"
admin.site.site_title = "Zynet"

router = DefaultRouter()
router.register("customers", st.CustomerViewSet, basename="staff-customers")
router.register("plans", st.PlanViewSet, basename="staff-plans")
router.register("coupons", st.CouponViewSet, basename="staff-coupons")
router.register("sites", st.SiteViewSet, basename="staff-sites")

urlpatterns = [
    path("django-admin/", admin.site.urls),
    # ---- accounts ----
    path("api/auth/register/", c.register),
    path("api/auth/login/", c.login),
    path("api/auth/otp/request/", c.otp_request),
    path("api/auth/otp/verify/", c.otp_verify),
    path("api/auth/reset/request/", rs.reset_request),
    path("api/auth/reset/confirm/", rs.reset_confirm),
    path("api/public/settings/", cm.public_settings),
    # ---- customer app ----
    path("api/me/", c.me),
    path("api/plans/", c.plans),
    path("api/billing/upgrade-preview/", c.upgrade_preview),
    path("api/billing/downgrade/", c.downgrade),
    path("api/billing/borrow/", cm.borrow),
    path("api/billing/pause/", cm.pause),
    path("api/billing/resume/", cm.resume),
    path("api/coupons/check/", c.check_coupon),
    path("api/coupons/free-time/", c.redeem_free_time),
    path("api/doctor/", cm.doctor),
    path("api/usage/", cm.usage),
    path("api/history/", cm.history),
    path("api/receipts/<int:payment_id>/", cm.receipt),
    path("api/referrals/", cm.referrals),
    path("api/assistant/", cm.assistant),
    path("api/privacy/export/", cm.privacy_export),
    path("api/privacy/delete/", cm.privacy_delete),
    path("api/installations/book/", cm.book_installation),
    path("api/wifi/", cm.wifi),
    path("api/push/subscribe/", cm.push_subscribe),
    path("api/support/tickets/", s.tickets),
    path("api/support/tickets/<int:ticket_id>/messages/", cm.ticket_messages),
    path("api/support/photos/<int:photo_id>/", s.photo),
    # ---- public ----
    path("api/status/", cm.status_page),
    path("api/coverage/", cm.coverage),
    path("api/hotspots/", cm.hotspots),
    path("api/account-lookup/", cm.account_lookup),
    path("api/pay-for/", cm.pay_for),
    # ---- payments ----
    path("api/payments/pay/", p.pay),
    path("api/payments/status/<uuid:reference>/", p.payment_status),
    path("api/payments/mpesa/stk/callback/<str:token>/", p.mpesa_stk_callback),
    path("api/payments/mpesa/c2b/validation/<str:token>/", p.mpesa_c2b_validation),
    path("api/payments/mpesa/c2b/confirmation/<str:token>/", p.mpesa_c2b_confirmation),
    path("api/payments/bank/webhook/", p.bank_webhook),
    path("api/payments/card/webhook/", p.card_webhook),
    path("api/payments/bank/statement/", p.bank_statement_upload),
    path("api/payments/bank/claim/", p.bank_claim),
    path("api/payments/unmatched/", p.unmatched_list),
    path("api/payments/unmatched/<int:payment_id>/assign/", p.unmatched_assign),
    # ---- hotspot ----
    path("api/hotspot/buy/", p.hotspot_buy),
    path("api/hotspot/status/<uuid:reference>/", p.hotspot_status),
    path("api/hotspot/login/", c.voucher_login),
    path("api/hotspot/roaming/", cm.hotspot_roaming),
    path("api/hotspot/session/", cm.hotspot_session),
    path("api/hotspot/suggest/", cm.hotspot_suggest),
    path("api/hotspot/sponsored/", cm.sponsored_offer),
    path("api/hotspot/sponsored/claim/", cm.sponsored_claim),
    path("api/me/equipment/", cm.my_equipment),
    path("api/me/equipment/<int:plan_id>/pay/", cm.equipment_pay),
    path("api/staff/sponsors/", st.sponsors),
    path("api/staff/sponsors/<int:sponsor_id>/", st.sponsor_detail),
    path("api/staff/customers/<int:customer_id>/equipment/", st.customer_equipment),
    path("api/staff/equipment/", st.equipment_overview),
    path("api/coverage/request/", cm.coverage_request),
    # ---- channels ----
    path("api/channels/ussd/", ch.ussd),
    path("api/channels/whatsapp/", ch.whatsapp),
    # ---- network ----
    path("api/network/heartbeat/", nw.heartbeat),
    path("api/network/cpe-signal/", nw.cpe_signal),
    path("api/staff/routers/", stm.routers),
    path("api/staff/router-setup/", stm.router_setup),
    path("api/staff/router-setup/<int:site_id>/", stm.router_config),
    # ---- technician app ----
    path("api/tech/jobs/", op.my_jobs),
    path("api/tech/jobs/<int:job_id>/", op.job_detail),
    path("api/tech/jobs/<int:job_id>/complete/", op.job_complete),
    path("api/tech/jobs/<int:job_id>/claim/", op.job_claim),
    path("api/tech/jobs/<int:job_id>/live/", op.job_live),
    path("api/tech/summary/", op.summary),
    path("api/tech/inventory/", op.inventory),
    path("api/tech/sites/", op.sites),
    path("api/tech/sites/<int:site_id>/check/", op.site_check),
    # ---- agent app ----
    path("api/agent/me/", ag.me),
    path("api/agent/sell-voucher/", ag.sell_voucher),
    path("api/agent/renew/", ag.renew_customer),
    path("api/agent/register/", ag.register_customer),
    path("api/agent/lookup/", ag.lookup),
    path("api/agent/customers/", ag.customers),
    path("api/agent/sales/", ag.sales),
    path("api/agent/float/", ag.float_topup),
    # ---- admin dashboard ----
    path("api/staff/dashboard/", st.dashboard),
    path("api/staff/claims/", stm.claims),
    path("api/staff/claims/<int:claim_id>/", stm.claim_decide),
    path("api/staff/broadcast/", stm.broadcast),
    path("api/staff/customers/<int:customer_id>/message/", stm.customer_message),
    path("api/staff/customers/<int:customer_id>/change-plan/", stm.customer_change_plan),
    path("api/staff/customers/<int:customer_id>/extra/", stm.customer_extra),
    path("api/staff/wifi-codes/", stm.vouchers),
    path("api/staff/reports/<str:kind>/", stm.report),
    path("api/staff/search/", stm.search),
    path("api/staff/analytics/", st.analytics),
    path("api/staff/payments/", st.payments),
    path("api/staff/tickets/", st.tickets),
    path("api/staff/tickets/<int:ticket_id>/", st.ticket_update),
    path("api/staff/vouchers/batch/", st.voucher_batch),
    path("api/staff/incidents/", st.incidents),
    path("api/staff/incidents/<int:incident_id>/resolve/", st.incident_resolve),
    path("api/staff/jobs/", st.jobs),
    path("api/staff/jobs/<int:job_id>/assign/", st.job_assign),
    path("api/staff/devices/", st.devices),
    path("api/staff/users/", st.staff_users),
    path("api/staff/agents/", st.agents),
    path("api/staff/agents/<int:agent_id>/topup/", st.agent_topup),
    path("api/staff/audit/", st.audit_log),
    path("api/staff/pause-requests/", st.pause_requests),
    path("api/staff/settings/", st.business_settings),
    path("api/staff/alerts/", st.alerts),
    path("api/staff/alerts/<int:alert_id>/", st.alert_action),
    path("api/staff/noc/", st.noc),
    path("api/staff/register-customer/", st.customer_register),
    path("api/staff/customers/<int:customer_id>/delete/", st.customer_delete),
    path("api/staff/team/", st.team),
    path("api/staff/team/<str:username>/", st.team_member),
    path("api/staff/agents/<int:agent_id>/remove/", st.agent_delete),
    path("api/staff/coverage-demand/", st.coverage_demand),
    path("api/staff/me/", st.staff_me),
    path("api/staff/pause-requests/<int:request_id>/decide/", st.pause_decide),
    path("api/staff/", include(router.urls)),
]

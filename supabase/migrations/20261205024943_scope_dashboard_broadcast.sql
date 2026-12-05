alter policy dealpilot_dashboard_refresh on realtime.messages using (
    extension='broadcast' and topic=(select realtime.topic()) and (select realtime.topic()) like 'dealpilot:%'
    and dealpilot_gateway.staff_of(substring((select realtime.topic()) from 11))
);

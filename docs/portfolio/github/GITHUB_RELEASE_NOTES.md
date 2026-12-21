# OTShield v1.0.0

First release.

**Included**
- Virtual OT lab: 9 simulated assets, 5 zones, 12 loopback TCP services
- Policy engine with priorities, deny-overrides and default deny
- Policy Enforcement Gateway with a full decision trace
- 14 validation scenarios with device-side receipts
- 15 rule-base checks
- Streamlit dashboard (11 pages), Markdown and PDF reports
- Restricted public-demo mode (`OTSHIELD_PUBLIC_DEMO=1`)

**Recorded results ({{DATE}}, Windows 11, Python {{PYTHON}})**
- Automated tests: {{TESTS}} passed
- Acceptance checks: {{ACC}} passed
- Validation scenarios: {{SCEN}} passed

**Known limitations**
- Simulated protocols, TCP only, loopback only
- No login on the dashboard
- Tested on Windows 11 only

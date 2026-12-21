# LinkedIn Projects entry

**Name:** OTShield - Industrial Network Segmentation & Security Validation Platform

**Overview**
A Windows-native platform that models an OT/ICS network as zones, conduits and policies, enforces the policies in an
isolated virtual lab, and verifies them with real TCP connections.

**Objectives**
- Show how segmentation intent becomes enforceable rules.
- Verify each rule with evidence instead of assuming it works.
- Find weak rules before they matter, in a place where testing is safe.

**Architecture**
Streamlit dashboard, validation engine, traffic generator, Policy Enforcement Gateway, policy engine, 12 simulated device
services, misconfiguration analyzer, reporting engine, SQLite database.

**Technologies**
Python 3.11, sockets and threading, Streamlit, Plotly, NetworkX, Pandas, Pydantic, SQLite, ReportLab, Pytest.

**Features**
- Interactive topology built from the database
- Policy management with priorities, deny-overrides and default deny
- 14 validation scenarios, including policy change and retest
- 15 rule-base checks
- Guided demo, connection logs, PDF and Markdown reports

**Validation method**
Each simulated asset connects from its own loopback address. A test passes only if seven checks agree, including a
receipt written by the destination device itself.

**Results (latest recorded run, {{DATE}})**
{{TESTS}} automated tests, {{SCEN}} scenarios and {{ACC}} acceptance checks passed.

**Limitations**
Application-level enforcement on loopback, simulated protocols, TCP only. Not a production firewall and not an ISA/IEC
62443 assessment.

**Possible next steps**
Modbus function-code rules, time-limited maintenance access, import of real firewall rule formats, scheduled validation.

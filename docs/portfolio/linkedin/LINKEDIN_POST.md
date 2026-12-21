# LinkedIn post (English)

Attach the carousel PDF or the video. Copy the text between the lines.

---

A firewall rule on paper is not proof that a PLC is out of reach.

I built OTShield to practise closing that gap: a Windows-native lab that models an industrial network, enforces segmentation rules, and then tests every rule with a real TCP connection.

Why it matters: on a flat OT network, one compromised office PC can talk directly to a controller. Zones and conduits limit that, but only if the rules do what everyone thinks they do.

How it works:
• 9 simulated assets (HMI, SCADA server, PLCs, jump server and others) in 5 security zones
• A gateway identifies who is connecting, applies the policy and forwards only what is allowed
• The simulated PLC keeps its own record of what it received, so the gateway's word is never the only evidence

Three tests I like to show:
• HMI to PLC on Modbus/502: allowed, and the PLC confirms it
• IT workstation to the same PLC: denied, and the PLC saw nothing
• Switch off one rule and repeat the first test: the same connection is now blocked

An analyzer also reviews the rule base for any-to-any, conflicting and shadowed rules, and says which problems real traffic actually demonstrated.

Results of the latest recorded run: {{TESTS}} automated tests, {{SCEN}} validation scenarios and {{ACC}} acceptance checks passed.

What it is not: a production firewall, or an ISA/IEC 62443 assessment. I used the standard's zones-and-conduits idea as a design reference. The protocols are simulated and everything stays on one laptop.

Built with Python, Streamlit, SQLite, Plotly, NetworkX and Pytest.

If you work in OT: which segmentation rule do you most often find does not behave as documented?

#OTSecurity #ICSSecurity #NetworkSegmentation #Python #CyberSecurity

---

Once the repository is public, add its link in the first comment.

# OTShield - Automated Test Report

*Generated from an actual pytest execution on 2026-12-19 00:21:10 (64.0 s, Python 3.11.9, Windows-10-10.0.26300-SP0).*

| Metric | Value |
|---|---|
| Total tests | 92 |
| Passed | 92 |
| Failed / errors | 0 |
| Skipped | 0 |
| Pass percentage (of executed) | 100.0% |
| pytest exit code | 0 |

## Results by layer

| Layer | Passed / Total |
|---|---|
| unit | 41 / 41 |
| integration | 34 / 34 |
| end_to_end | 17 / 17 |

## Failed tests

None.

## All test cases

| Layer | Test | Status | Time (s) |
|---|---|---|---|
| end_to_end | `test_scenarios_e2e::test_scenario[S01]` | PASSED | 0.21 |
| end_to_end | `test_scenarios_e2e::test_scenario[S02]` | PASSED | 0.18 |
| end_to_end | `test_scenarios_e2e::test_scenario[S03]` | PASSED | 0.18 |
| end_to_end | `test_scenarios_e2e::test_scenario[S04]` | PASSED | 0.14 |
| end_to_end | `test_scenarios_e2e::test_scenario[S05]` | PASSED | 0.14 |
| end_to_end | `test_scenarios_e2e::test_scenario[S06]` | PASSED | 0.18 |
| end_to_end | `test_scenarios_e2e::test_scenario[S07]` | PASSED | 0.16 |
| end_to_end | `test_scenarios_e2e::test_scenario[S08]` | PASSED | 0.15 |
| end_to_end | `test_scenarios_e2e::test_scenario[S09]` | PASSED | 0.15 |
| end_to_end | `test_scenarios_e2e::test_scenario[S11]` | PASSED | 0.15 |
| end_to_end | `test_scenarios_e2e::test_scenario[S12]` | PASSED | 0.20 |
| end_to_end | `test_scenarios_e2e::test_scenario[S13]` | PASSED | 0.17 |
| end_to_end | `test_scenarios_e2e::test_scenario[S14]` | PASSED | 0.17 |
| end_to_end | `test_scenarios_e2e::test_scenario10_policy_modification_and_restore` | PASSED | 0.27 |
| end_to_end | `test_scenarios_e2e::test_full_workflow_and_metrics` | PASSED | 1.16 |
| end_to_end | `test_scenarios_e2e::test_misconfiguration_is_caught_by_validation` | PASSED | 0.72 |
| end_to_end | `test_scenarios_e2e::test_demo_reset_restores_baseline` | PASSED | 0.89 |
| integration | `test_gateway_lab::test_lab_starts_all_services_on_loopback_only` | PASSED | 0.12 |
| integration | `test_gateway_lab::test_gateway_refuses_non_loopback_bind` | PASSED | 0.10 |
| integration | `test_gateway_lab::test_allowed_connection_reaches_destination` | PASSED | 0.17 |
| integration | `test_gateway_lab::test_denied_connection_never_reaches_destination` | PASSED | 0.14 |
| integration | `test_gateway_lab::test_decision_logging` | PASSED | 0.16 |
| integration | `test_gateway_lab::test_unknown_source_identity` | PASSED | 0.14 |
| integration | `test_gateway_lab::test_identity_spoofing_is_denied` | PASSED | 0.14 |
| integration | `test_gateway_lab::test_claimed_identity_fallback_when_aliases_disabled` | PASSED | 0.18 |
| integration | `test_gateway_lab::test_malformed_and_unsupported_messages` | PASSED | 0.16 |
| integration | `test_gateway_lab::test_admin_requires_token` | PASSED | 0.18 |
| integration | `test_gateway_lab::test_policy_modification_changes_runtime_behaviour` | PASSED | 0.23 |
| integration | `test_gateway_lab::test_new_asset_and_zone_management_with_service_sync` | PASSED | 0.23 |
| integration | `test_gateway_lab::test_allowed_but_service_down_is_reported` | PASSED | 2.22 |
| integration | `test_launcher_safety::test_lab_of_another_instance_is_not_reported_as_ours` | PASSED | 0.20 |
| integration | `test_launcher_safety::test_stop_lab_leaves_another_instance_running` | PASSED | 0.15 |
| integration | `test_launcher_safety::test_start_lab_reports_occupied_gateway_port` | PASSED | 0.65 |
| integration | `test_launcher_safety::test_unrelated_pid_is_not_recognised_as_dashboard` | PASSED | 1.33 |
| integration | `test_launcher_safety::test_ports_can_be_overridden_by_environment` | PASSED | 0.00 |
| integration | `test_process_and_reports::test_lab_process_start_validate_stop` | PASSED | 4.74 |
| integration | `test_process_and_reports::test_persistence_across_connections` | PASSED | 0.18 |
| integration | `test_process_and_reports::test_report_generation` | PASSED | 1.07 |
| integration | `test_public_mode::test_normal_mode_offers_editing` | PASSED | 8.02 |
| integration | `test_public_mode::test_public_mode_has_no_edit_controls[overview]` | PASSED | 2.32 |
| integration | `test_public_mode::test_public_mode_has_no_edit_controls[demo]` | PASSED | 4.39 |
| integration | `test_public_mode::test_public_mode_has_no_edit_controls[topology]` | PASSED | 2.28 |
| integration | `test_public_mode::test_public_mode_has_no_edit_controls[zones]` | PASSED | 2.26 |
| integration | `test_public_mode::test_public_mode_has_no_edit_controls[assets]` | PASSED | 2.28 |
| integration | `test_public_mode::test_public_mode_has_no_edit_controls[policies]` | PASSED | 2.28 |
| integration | `test_public_mode::test_public_mode_has_no_edit_controls[analysis]` | PASSED | 2.32 |
| integration | `test_public_mode::test_public_mode_has_no_edit_controls[validation]` | PASSED | 4.28 |
| integration | `test_public_mode::test_public_mode_has_no_edit_controls[logs]` | PASSED | 2.29 |
| integration | `test_public_mode::test_public_mode_has_no_edit_controls[reports]` | PASSED | 2.37 |
| integration | `test_public_mode::test_public_mode_settings_url_falls_back_to_overview` | PASSED | 2.36 |
| integration | `test_public_mode::test_public_mode_hides_local_paths` | PASSED | 4.45 |
| unit | `test_analyzer::test_baseline_findings_are_limited_and_honest` | PASSED | 0.12 |
| unit | `test_analyzer::test_misconfig_pack_detected` | PASSED | 0.11 |
| unit | `test_analyzer::test_shadow_coverage_logic` | PASSED | 0.10 |
| unit | `test_analyzer::test_insecure_default_and_missing_unknown_deny` | PASSED | 0.11 |
| unit | `test_analyzer::test_finding_fields_complete` | PASSED | 0.11 |
| unit | `test_analyzer::test_multi_hop_reachability_uses_engine_decisions` | PASSED | 0.11 |
| unit | `test_database::test_schema_and_seed` | PASSED | 0.09 |
| unit | `test_database::test_initialize_idempotent` | PASSED | 0.10 |
| unit | `test_database::test_zone_crud_and_dependency_validation` | PASSED | 0.09 |
| unit | `test_database::test_asset_crud_services_and_dependencies` | PASSED | 0.09 |
| unit | `test_database::test_duplicate_logical_ip_rejected` | PASSED | 0.09 |
| unit | `test_database::test_conduit_crud` | PASSED | 0.10 |
| unit | `test_database::test_policy_crud_and_audit_before_after` | PASSED | 0.10 |
| unit | `test_database::test_restore_baseline_policies` | PASSED | 0.11 |
| unit | `test_database::test_backup_restore_and_reset` | PASSED | 0.17 |
| unit | `test_database::test_metrics_empty_are_zero_not_fabricated` | PASSED | 0.09 |
| unit | `test_models::test_zone_valid_and_id_normalized` | PASSED | 0.00 |
| unit | `test_models::test_zone_rejects_bad_ids[]` | PASSED | 0.00 |
| unit | `test_models::test_zone_rejects_bad_ids[a]` | PASSED | 0.00 |
| unit | `test_models::test_zone_rejects_bad_ids[bad id]` | PASSED | 0.00 |
| unit | `test_models::test_zone_rejects_bad_ids[xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx]` | PASSED | 0.00 |
| unit | `test_models::test_zone_rejects_bad_ids[-LEAD]` | PASSED | 0.00 |
| unit | `test_models::test_zone_rejects_bad_type_and_sl` | PASSED | 0.00 |
| unit | `test_models::test_asset_valid` | PASSED | 0.00 |
| unit | `test_models::test_asset_rejects_invalid_ip_and_non_loopback_alias` | PASSED | 0.00 |
| unit | `test_models::test_service_tcp_only_and_port_range` | PASSED | 0.00 |
| unit | `test_models::test_conduit_validation` | PASSED | 0.00 |
| unit | `test_models::test_policy_defaults_and_validation` | PASSED | 0.00 |
| unit | `test_policy_engine::test_default_deny_when_no_rule` | PASSED | 0.00 |
| unit | `test_policy_engine::test_default_action_configurable` | PASSED | 0.00 |
| unit | `test_policy_engine::test_specific_allow_matches` | PASSED | 0.00 |
| unit | `test_policy_engine::test_port_mismatch_falls_to_default` | PASSED | 0.00 |
| unit | `test_policy_engine::test_priority_lower_number_wins` | PASSED | 0.00 |
| unit | `test_policy_engine::test_deny_overrides_at_equal_priority` | PASSED | 0.00 |
| unit | `test_policy_engine::test_disabled_rules_ignored` | PASSED | 0.00 |
| unit | `test_policy_engine::test_deterministic_regardless_of_input_order` | PASSED | 0.00 |
| unit | `test_policy_engine::test_unknown_source_semantics` | PASSED | 0.00 |
| unit | `test_policy_engine::test_protocol_any_and_zone_selectors` | PASSED | 0.00 |
| unit | `test_policy_engine::test_baseline_policy_decisions` | PASSED | 0.00 |
| unit | `test_report_data::test_report_blocks_cover_all_sections` | PASSED | 0.10 |
| unit | `test_report_data::test_report_states_no_results_when_none` | PASSED | 0.10 |

## Known limitations

- Tests exercise the application-level gateway on loopback; they do not test real network devices, VLANs or Windows Firewall.
- Industrial protocols are simulated at message level (no real Modbus/S7 framing).
- Integration tests use ephemeral loopback ports so they can run while the dashboard lab is running.

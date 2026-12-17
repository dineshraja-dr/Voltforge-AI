export type NavTab =
  | "dashboard"
  | "new-design"
  | "workspace"
  | "catalog"
  | "standards"
  | "rules"
  | "calculations"
  | "layout"
  | "verification"
  | "reports"
  | "evaluation"
  | "rule2diff"
  | "history"
  | "settings";

export interface TrackedField<T = unknown> {
  value: T | null;
  unit?: string | null;
  provenance:
    | "user_supplied"
    | "ai_extracted"
    | "engineer_confirmed"
    | "calculated"
    | "assumed"
    | "unknown";
  confidence?: number | null;
  notes?: string | null;
}

export interface PanelSpecification {
  motor_power_kw: TrackedField<number>;
  supply_voltage_v: TrackedField<number>;
  phase: TrackedField<string>;
  frequency_hz: TrackedField<number>;
  motor_type: TrackedField<string>;
  starting_method: TrackedField<string>;
  motor_nameplate_current_a: TrackedField<number>;
  power_factor: TrackedField<number>;
  efficiency: TrackedField<number>;
  installation_environment: TrackedField<string>;
  ambient_temperature_c: TrackedField<number>;
  control_voltage: TrackedField<string>;
  enclosure: TrackedField<string>;
  standards_track: TrackedField<string>;
  supply_fault_level_ka: TrackedField<number>;
  duty_cycle: TrackedField<string>;
  isolation_required: TrackedField<boolean>;
  engineer_confirmed: boolean;
  confirmed_by?: string | null;
  missing_mandatory_fields: string[];
  missing_recommended_fields: string[];
  ambiguities: { field: string; message: string; suggested_options: string[] }[];
  contradictions: { code: string; severity: string; fields: string[]; message: string }[];
  out_of_scope_reasons: string[];
  validation_passed: boolean;
}

export interface DesignSummaryItem {
  id: string;
  title: string;
  standards_track: string;
  status: string;
  current_revision: number;
  updated_at?: string;
  has_calculations: boolean;
  has_verification: boolean;
}

export interface ElectricalTerminal {
  id: string;
  label: string;
  connection_required: boolean;
}

export interface ElectricalComponent {
  id: string;
  device_tag: string;
  symbol_id: string;
  terminals: ElectricalTerminal[];
  manufacturer?: string | null;
  part_number?: string | null;
  data_status: "verified" | "partial" | "unknown";
}

export interface ComponentPlacement {
  component_id: string;
  page_id: string;
  x: number;
  y: number;
  rotation_degrees: number;
}

export interface ElectricalSchematic {
  schema_version: string;
  design_id: string;
  revision: number;
  standards_track: "IEC" | "UL";
  pages: { id: string; number: number; title: string }[];
  components: ElectricalComponent[];
  nets: {
    id: string;
    wire_number?: string | null;
    label?: string | null;
    connections: { component_id: string; terminal_id: string }[];
  }[];
  placements: ComponentPlacement[];
  wire_routes: {
    id: string;
    net_id: string;
    page_id: string;
    points: { x: number; y: number }[];
  }[];
  junctions: {
    id: string;
    net_id: string;
    page_id: string;
    point: { x: number; y: number };
  }[];
}

export interface DesignDetail {
  id: string;
  title: string;
  brief_text: string;
  standards_track: string;
  status: string;
  current_revision: number;
  created_at?: string;
  updated_at?: string;
  spec?: PanelSpecification | null;
  clarification?: {
    questions: {
      field: string;
      priority: string;
      question: string;
      options: string[];
      rationale: string;
    }[];
    source: string;
  } | null;
  calculations?: {
    version: string;
    calculations: any[];
    summary: Record<string, any>;
    assumptions_used: any[];
    warnings: string[];
  } | null;
  selection?: {
    catalog_version: string;
    standards_track: string;
    selections: any[];
    selected_components_by_id: Record<string, any>;
    warnings: string[];
  } | null;
  compatibility?: {
    overall_status: string;
    checks: any[];
    missing_evidence: string[];
    unsupported_combinations: string[];
  } | null;
  rules?: {
    ruleset_version: string;
    standards_track: string;
    results: any[];
    status_counts: Record<string, number>;
  } | null;
  layout?: {
    layout_revision: number;
    enclosure_model: string;
    enclosure_internal_mm: Record<string, number>;
    zones: string[];
    placements: any[];
    constraint_checks: any[];
    flow_nodes: any[];
    flow_edges: any[];
    electrical_schematic: ElectricalSchematic;
    connectivity_report: {
      valid: boolean;
      net_count: number;
      connected_terminal_count: number;
      branch_net_count: number;
      issues: { code: string; severity: string; message: string; object_ids: string[] }[];
    };
    schematic_pages: {
      page_id: string;
      page_number: number;
      title: string;
      svg: string;
    }[];
    schematic_svg: string;
    panel_layout_svg: string;
    disclaimer: string;
  } | null;
  verification?: {
    design_revision: number;
    design_status: string;
    gates: any[];
    status_counts: Record<string, number>;
    ready_for_human_approval: boolean;
    physical_tests_required: string[];
    blocking_issues: string[];
    summary: string;
  } | null;
  report?: Record<string, any> | null;
}

export interface SystemSettingsStatus {
  gemini_configured: boolean;
  gemini_model: string;
  gemini_connection_status: "not_tested" | "connected" | "failed";
  gemini_last_checked_at: string | null;
  gemini_connection_message: string | null;
  env_source: string;
  database_dialect: string;
  catalog_version: string;
  ruleset_version: string;
  calculation_engine_version: string;
}
